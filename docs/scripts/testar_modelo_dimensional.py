"""Cria o esquema estrela de docs/modelo-dimensional.sql em DuckDB, carrega os
dados, valida o modelo e roda a consulta analítica do arquivo.

Validações:
- o fato tem uma linha por evento (mesmo total de events.parquet);
- toda chave estrangeira do fato encontra a dimensão;
- a receita por categoria do modelo é igual à saída do estágio sql
  (revenue_by_category.csv) da mesma base.

Uso (na raiz do repositório):
    python docs/scripts/testar_modelo_dimensional.py --dados data/amostra \
        --saidas docs/dados/amostra --destino docs/dados/amostra/modelo_dimensional_consulta.csv

O segredo da pseudonimização vem de MF_SEGREDO_USUARIO; o valor padrão serve
só para este teste local e não deve ser usado em produção.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import duckdb
import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
DDL = RAIZ / "docs" / "modelo-dimensional.sql"


def separar_sql() -> tuple[list[str], str]:
    texto = DDL.read_text(encoding="utf-8")
    ddl, consulta = texto.split("-- consulta\n", 1)
    # Remove comentários de linha antes de separar por ";" (comentários podem ter ";").
    sem_comentarios = "\n".join(linha.split("--", 1)[0] for linha in ddl.splitlines())
    comandos = [c.strip() for c in sem_comentarios.split(";") if c.strip()]
    return comandos, consulta.strip().rstrip(";")


def carregar(con: duckdb.DuckDBPyConnection, dados: Path, saidas: Path, segredo: str) -> None:
    ev = str(dados / "events.parquet")
    pr = str(dados / "products.parquet")
    con.execute(f"""
        CREATE TEMP TABLE stg_eventos AS
        SELECT *, to_timestamp(ts) AT TIME ZONE 'UTC' AS ts_utc FROM read_parquet('{ev}')""")
    con.execute(f"""
        INSERT INTO dim_data
        SELECT CAST(strftime(d, '%Y%m%d') AS INTEGER), d, year(d), quarter(d), month(d),
               strftime(d, '%Y-%m'), day(d), isodow(d),
               ['segunda','terca','quarta','quinta','sexta','sabado','domingo'][isodow(d)],
               isodow(d) >= 6
        FROM (SELECT CAST(range AS DATE) AS d
              FROM range((SELECT CAST(min(ts_utc) AS DATE) FROM stg_eventos),
                         (SELECT CAST(max(ts_utc) AS DATE) FROM stg_eventos) + INTERVAL 1 DAY,
                         INTERVAL 1 DAY))""")
    # Carga inicial: uma versão por produto, válida desde o primeiro dia carregado.
    con.execute(f"""
        INSERT INTO dim_produto
        SELECT row_number() OVER (ORDER BY product_id), product_id, category, brand, title,
               CAST(price AS DECIMAL(12,2)), (SELECT min(data) FROM dim_data), DATE '9999-12-31', TRUE
        FROM read_parquet('{pr}')""")
    con.execute("""
        INSERT INTO dim_tipo_evento VALUES
            (1, 'view', 1, 'visualização do produto', FALSE),
            (2, 'add_to_cart', 2, 'adição ao carrinho', FALSE),
            (3, 'purchase', 3, 'compra', TRUE)""")
    con.execute("""
        INSERT INTO dim_usuario
        SELECT row_number() OVER (ORDER BY user_id), sha256(CAST(user_id AS VARCHAR) || ?),
               user_id % 10, CAST(strftime(min(ts_utc), '%Y%m%d') AS INTEGER)
        FROM stg_eventos GROUP BY user_id""", [segredo])
    con.execute("""
        INSERT INTO fato_evento
        SELECT e.event_id,
               CAST(strftime(e.ts_utc, '%Y%m%d') AS INTEGER),
               p.produto_sk, u.usuario_sk, t.tipo_evento_sk,
               e.ts_utc, hour(e.ts_utc), 1,
               CASE WHEN t.gera_receita THEN CAST(e.price AS DECIMAL(12,2)) ELSE 0 END,
               CAST(e.price AS DECIMAL(12,2)),
               CAST(round(e.price / p.preco_catalogo, 4) AS DECIMAL(8,4))
        FROM stg_eventos e
        JOIN dim_produto p ON p.product_id = e.product_id AND p.versao_atual
        JOIN dim_usuario u ON u.usuario_hash = sha256(CAST(e.user_id AS VARCHAR) || ?)
        JOIN dim_tipo_evento t ON t.event_type = e.event_type""", [segredo])
    sentimento = saidas / "sentiment.csv"
    if sentimento.exists():
        con.execute(f"""
            INSERT INTO fato_review
            SELECT r.review_id, p.produto_sk, r.rating, s.sentiment, s.tokens, 1
            FROM read_json('{dados / "reviews.jsonl"}', format='newline_delimited') r
            JOIN read_csv('{sentimento}', header=true, all_varchar=true) s ON s.review_id = r.review_id
            JOIN dim_produto p ON p.product_id = r.product_id AND p.versao_atual""")


def validar(con: duckdb.DuckDBPyConnection, dados: Path, saidas: Path) -> dict:
    eventos = con.execute(f"SELECT count(*) FROM read_parquet('{dados / 'events.parquet'}')").fetchone()[0]
    fato = con.execute("SELECT count(*) FROM fato_evento").fetchone()[0]
    orfaos = con.execute("""
        SELECT count(*) FROM fato_evento f
        LEFT JOIN dim_data d USING (data_sk) LEFT JOIN dim_produto p USING (produto_sk)
        LEFT JOIN dim_usuario u USING (usuario_sk) LEFT JOIN dim_tipo_evento t USING (tipo_evento_sk)
        WHERE d.data_sk IS NULL OR p.produto_sk IS NULL OR u.usuario_sk IS NULL OR t.tipo_evento_sk IS NULL
    """).fetchone()[0]
    receita = con.execute("""
        SELECT p.categoria AS category, CAST(SUM(f.valor_receita) AS DECIMAL(18,2)) AS revenue
        FROM fato_evento f JOIN dim_produto p USING (produto_sk)
        GROUP BY 1 HAVING SUM(CASE WHEN f.tipo_evento_sk = 3 THEN 1 ELSE 0 END) > 0 ORDER BY 1
    """).df()
    receita["revenue"] = receita["revenue"].map(lambda v: f"{float(v):.2f}")
    esperado = pd.read_csv(saidas / "revenue_by_category.csv", dtype=str)
    linhas = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
              for t in ("dim_data", "dim_produto", "dim_usuario", "dim_tipo_evento", "fato_evento", "fato_review")}
    return {
        "linhas_por_tabela": linhas,
        "fato_igual_eventos": fato == eventos,
        "fks_orfas": orfaos,
        "receita_igual_estagio_sql": receita.reset_index(drop=True).equals(esperado.reset_index(drop=True)),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dados", type=Path, required=True)
    ap.add_argument("--saidas", type=Path, required=True)
    ap.add_argument("--destino", type=Path, required=True)
    args = ap.parse_args()

    segredo = os.environ.get("MF_SEGREDO_USUARIO", "segredo-apenas-para-teste-local")
    con = duckdb.connect()
    comandos, consulta = separar_sql()
    for comando in comandos:
        con.execute(comando)
    carregar(con, args.dados, args.saidas, segredo)
    resultado = validar(con, args.dados, args.saidas)
    df = con.execute(consulta).df()
    for coluna in ("visualizacoes", "carrinhos", "compras"):
        df[coluna] = df[coluna].astype("int64")
    args.destino.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.destino, index=False, lineterminator="\n")
    resultado["linhas_da_consulta"] = len(df)
    resultado["meses"] = int(df["ano_mes"].nunique())
    resultado["meses_em_primeiro_por_categoria"] = {
        k: int(v) for k, v in df[df["posicao_no_mes"] == 1]["categoria"].value_counts().sort_index().items()}
    resultado["taxa_conversao_mensal_min_max"] = [float(df["taxa_conversao_pct"].min()),
                                                  float(df["taxa_conversao_pct"].max())]
    resumo = args.destino.with_name("modelo_dimensional_validacao.json")
    resumo.write_text(json.dumps(resultado, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(resultado, ensure_ascii=False, indent=2))
    print(df.head(10).to_string(index=False))
    if not (resultado["fato_igual_eventos"] and resultado["fks_orfas"] == 0 and resultado["receita_igual_estagio_sql"]):
        raise SystemExit("validação do modelo dimensional falhou")


if __name__ == "__main__":
    main()
