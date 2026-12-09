"""Calcula todos os números citados na documentação da Parte C.

Lê os dados brutos (amostra e escala) e as saídas reais dos estágios
(gravadas por docs/scripts/rodar_estagios.sh) e do job ETL local, e grava
docs/dados/numeros.json. Nenhum número dos documentos é digitado à mão:
todos saem deste arquivo.

Uso (na raiz do repositório):
    python docs/scripts/calcular_numeros.py \
        --amostra data/amostra --saidas-amostra docs/dados/amostra \
        --escala aws-lab/data/escala --saidas-escala docs/dados/escala \
        --etl-escala aws-lab/data/saida_escala

--escala, --saidas-escala e --etl-escala são opcionais: sem eles, só a
amostra é calculada.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import sys

import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier

ARQUIVOS = (
    "events.jsonl",
    "events.parquet",
    "products.json",
    "products.parquet",
    "reviews.jsonl",
    "features.parquet",
    "titles.txt",
)
FORMATO = {
    "events.jsonl": "JSON Lines",
    "events.parquet": "Parquet (Snappy)",
    "products.json": "array JSON",
    "products.parquet": "Parquet (Snappy)",
    "reviews.jsonl": "JSON Lines (texto livre)",
    "features.parquet": "Parquet (Snappy)",
    "titles.txt": "texto puro",
}
RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "src"))
from mercadofacil.estagios import nlp  # noqa: E402  (mesmas regras do estágio nlp)

# Frases escritas por nós para expor limites do léxico (não vêm dos dados).
# O resultado de cada uma é calculado pelo próprio estágio nlp.
CASOS_LEXICO = (
    ("nao recomendo", "neg"),
    ("nao gostei", "neg"),
    ("nao e ruim", "pos"),
    ("muito ruim", "neg"),
    ("bem ruim", "neg"),
    ("super lento", "neg"),
    ("Excelente produto", "pos"),
    ("excelente!", "pos"),
    ("entrega ótima", "pos"),
    ("chegou rapido", "pos"),
    ("adorei mas quebrou", "neg"),
    ("que perfeito quebrou no primeiro dia", "neg"),
)

BLOCO_HDFS = 128 * 1024 * 1024  # 128 MiB, padrão do HDFS (dfs.blocksize)
REPLICACAO = 3


def _linhas_texto(caminho: Path) -> int:
    with open(caminho, "rb") as arq:
        return sum(1 for _ in arq)


def _linhas(caminho: Path) -> int:
    if caminho.suffix == ".parquet":
        import pyarrow.parquet as pq

        return pq.ParquetFile(caminho).metadata.num_rows
    if caminho.name == "products.json":
        return len(json.loads(caminho.read_text(encoding="utf-8")))
    return _linhas_texto(caminho)


def inventario(diretorio: Path) -> dict[str, Any]:
    """Bytes, linhas, bytes por linha e formato de cada arquivo."""
    arquivos = {}
    for nome in ARQUIVOS:
        caminho = diretorio / nome
        tamanho = caminho.stat().st_size
        linhas = _linhas(caminho)
        arquivos[nome] = {
            "formato": FORMATO[nome],
            "bytes": tamanho,
            "linhas": linhas,
            "bytes_por_linha": round(tamanho / linhas, 1),
        }
    total = sum(a["bytes"] for a in arquivos.values())
    return {"arquivos": arquivos, "bytes_total": total}


def perfil_eventos(diretorio: Path) -> dict[str, Any]:
    """Distribuição, cardinalidade e taxa de eventos derivada de ts."""
    ev = pd.read_parquet(diretorio / "events.parquet")
    pr = pd.read_parquet(diretorio / "products.parquet")
    contagem = ev["event_type"].value_counts().sort_index()
    ts_min, ts_max = int(ev["ts"].min()), int(ev["ts"].max())
    duracao_s = ts_max - ts_min
    intervalos = ev["ts"].sort_values().diff().dropna()
    por_dia = ev.groupby(pd.to_datetime(ev["ts"], unit="s", utc=True).dt.date).size()
    compras = ev[ev["event_type"] == "purchase"]
    return {
        "eventos": int(len(ev)),
        "event_counts": {k: int(v) for k, v in contagem.items()},
        "event_pct": {k: round(v / len(ev) * 100, 2) for k, v in contagem.items()},
        "usuarios_distintos": int(ev["user_id"].nunique()),
        "usuarios_com_compra": int(compras["user_id"].nunique()),
        "produtos_no_catalogo": int(len(pr)),
        "produtos_com_evento": int(ev["product_id"].nunique()),
        "categorias": int(pr["category"].nunique()),
        "marcas": int(pr["brand"].nunique()),
        "ts_inicio_utc": pd.to_datetime(ts_min, unit="s", utc=True).isoformat(),
        "ts_fim_utc": pd.to_datetime(ts_max, unit="s", utc=True).isoformat(),
        "duracao_dias": round(duracao_s / 86400, 2),
        "intervalo_mediano_s": float(intervalos.median()) if len(intervalos) else None,
        "eventos_por_minuto": round(len(ev) / (duracao_s / 60), 3) if duracao_s else None,
        "eventos_por_dia_mediana": float(por_dia.median()),
        "dias_com_evento": int(len(por_dia)),
        "receita_total": round(float(compras["price"].sum()), 2),
        "ticket_medio": round(float(compras["price"].mean()), 2) if len(compras) else None,
        "preco_evento_min": float(ev["price"].min()),
        "preco_evento_max": float(ev["price"].max()),
    }


def hdfs(bytes_arquivo: int) -> dict[str, Any]:
    """Blocos e espaço bruto de um arquivo no HDFS (128 MiB, replicação 3)."""
    blocos = math.ceil(bytes_arquivo / BLOCO_HDFS)
    ultimo = bytes_arquivo - (blocos - 1) * BLOCO_HDFS
    return {
        "bytes_arquivo": bytes_arquivo,
        "mib_arquivo": round(bytes_arquivo / 2**20, 2),
        "bloco_bytes": BLOCO_HDFS,
        "replicacao": REPLICACAO,
        "razao_arquivo_bloco": round(bytes_arquivo / BLOCO_HDFS, 4),
        "blocos_logicos": blocos,
        "blocos_cheios": blocos - 1,
        "ultimo_bloco_bytes": ultimo,
        "ultimo_bloco_mib": round(ultimo / 2**20, 2),
        "replicas_de_bloco": blocos * REPLICACAO,
        "espaco_bruto_bytes": bytes_arquivo * REPLICACAO,
        "espaco_bruto_mib": round(bytes_arquivo * REPLICACAO / 2**20, 2),
        "espaco_bruto_gib": round(bytes_arquivo * REPLICACAO / 2**30, 3),
        "espaco_se_blocos_cheios_gib": round(blocos * BLOCO_HDFS * REPLICACAO / 2**30, 3),
    }


def _metricas(y_true, y_pred) -> dict[str, Any]:
    p, r, f, s = precision_recall_fscore_support(y_true, y_pred, labels=[0, 1], zero_division=0)
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "classe_1": {"precision": round(float(p[1]), 4), "recall": round(float(r[1]), 4),
                     "f1": round(float(f[1]), 4), "suporte": int(s[1])},
        "classe_0": {"precision": round(float(p[0]), 4), "recall": round(float(r[0]), 4),
                     "f1": round(float(f[0]), 4), "suporte": int(s[0])},
        # linhas = real (0, 1); colunas = previsto (0, 1)
        "matriz_confusao": cm.tolist(),
    }


def avaliar_ml(diretorio: Path) -> dict[str, Any]:
    """Mesma configuração do estágio ml + linha de base + teste de vazamento."""
    df = pd.read_parquet(diretorio / "features.parquet")
    y = df["converteu"]
    resultado: dict[str, Any] = {
        "linhas": int(len(df)),
        "pct_positivos_total": round(float(y.mean()) * 100, 2),
    }

    def dividir(cols):
        return train_test_split(df[cols], y, test_size=0.3, random_state=42, shuffle=True)

    X_tr, X_te, y_tr, y_te = dividir(["price", "price_ratio", "user_bucket"])
    resultado["treino"] = int(len(y_tr))
    resultado["teste"] = int(len(y_te))
    resultado["positivos_treino"] = int(y_tr.sum())
    resultado["positivos_teste"] = int(y_te.sum())

    arvore = DecisionTreeClassifier(random_state=42).fit(X_tr, y_tr)
    resultado["arvore"] = _metricas(y_te, arvore.predict(X_te))
    resultado["arvore"]["profundidade"] = int(arvore.get_depth())
    resultado["arvore"]["folhas"] = int(arvore.get_n_leaves())
    resultado["arvore"]["accuracy_treino"] = round(float(accuracy_score(y_tr, arvore.predict(X_tr))), 4)

    # Linha de base: classe majoritária do TREINO (não olha o teste).
    majoritaria = int(y_tr.mode()[0])
    resultado["baseline_classe_majoritaria"] = majoritaria
    resultado["baseline"] = _metricas(y_te, [majoritaria] * len(y_te))

    # Vazamento: mesma árvore com event_type_idx como feature.
    X_tr2, X_te2, y_tr2, y_te2 = dividir(["price", "price_ratio", "user_bucket", "event_type_idx"])
    vazada = DecisionTreeClassifier(random_state=42).fit(X_tr2, y_tr2)
    resultado["com_event_type_idx"] = _metricas(y_te2, vazada.predict(X_te2))
    cruz = pd.crosstab(df["event_type_idx"], df["converteu"])
    resultado["event_type_idx_x_converteu"] = {
        str(int(i)): {str(int(c)): int(cruz.loc[i, c]) for c in cruz.columns} for i in cruz.index
    }
    return resultado


def sentimento_x_rating(diretorio: Path, sentiment_csv: Path) -> dict[str, Any]:
    """Tabela cruzada entre o sentimento calculado (léxico) e o rating."""
    rv = pd.read_json(diretorio / "reviews.jsonl", lines=True, dtype={"review_id": str})
    st = pd.read_csv(sentiment_csv, dtype={"review_id": str})
    df = rv.merge(st, on="review_id", how="inner")
    cruz = pd.crosstab(df["sentiment"], df["rating"])
    faixa = df["rating"].map(lambda r: "pos" if r >= 4 else ("neg" if r <= 2 else "neu"))
    df["tokens_pos"] = df["text"].map(lambda t: sum(1 for x in t.split() if x in nlp.POSITIVAS))
    df["tokens_neg"] = df["text"].map(lambda t: sum(1 for x in t.split() if x in nlp.NEGATIVAS))
    por_texto = (
        df.groupby("text")
        .agg(reviews=("review_id", "size"), sentiment=("sentiment", "first"),
             rating_min=("rating", "min"), rating_max=("rating", "max"),
             tokens_pos=("tokens_pos", "first"), tokens_neg=("tokens_neg", "first"))
        .reset_index()
        .sort_values("reviews", ascending=False)
    )
    return {
        "reviews": int(len(df)),
        "contagem": {k: int(v) for k, v in df["sentiment"].value_counts().sort_index().items()},
        "crosstab": {s: {str(int(r)): int(cruz.loc[s, r]) for r in cruz.columns} for s in cruz.index},
        "media_rating_por_sentimento": {k: round(float(v), 3) for k, v in df.groupby("sentiment")["rating"].mean().items()},
        "concordancia_com_faixa_de_rating_pct": round(float((faixa == df["sentiment"]).mean()) * 100, 2),
        "textos_distintos": int(df["text"].nunique()),
        "por_texto": por_texto.to_dict(orient="records"),
    }


def casos_lexico() -> list[dict[str, Any]]:
    """Roda frases de teste pelo classificador do estágio nlp."""
    casos = []
    for frase, esperado in CASOS_LEXICO:
        tokens = nlp.tokenizar(frase)
        casos.append({
            "frase": frase,
            "esperado_por_um_humano": esperado,
            "positivos": [t for t in tokens if t in nlp.POSITIVAS],
            "negativos": [t for t in tokens if t in nlp.NEGATIVAS],
            "lexico": nlp.classificar(tokens),
        })
    return casos


def ler_saidas(diretorio: Path) -> dict[str, Any]:
    """Lê as saídas reais dos estágios gravadas por rodar_estagios.sh."""
    saidas: dict[str, Any] = {}
    for nome in ("revenue_by_category.csv", "top_categories.csv", "dashboard_dataset.csv",
                 "event_counts.csv", "wordcount.csv", "revenue_by_user.csv", "tempos.csv"):
        caminho = diretorio / nome
        if caminho.exists():
            saidas[nome] = pd.read_csv(caminho, dtype=str).to_dict(orient="records")
    for nome in ("ml_metrics.json", "catalog_query.json", "pipeline_summary.json"):
        caminho = diretorio / nome
        if caminho.exists():
            saidas[nome] = json.loads(caminho.read_text(encoding="utf-8"))
    if (diretorio / "revenue_by_user.csv").exists():
        rbu = pd.read_csv(diretorio / "revenue_by_user.csv")
        saidas["usuarios_com_receita"] = int(len(rbu))
    if (diretorio / "wordcount.csv").exists():
        saidas["palavras_distintas"] = int(len(pd.read_csv(diretorio / "wordcount.csv")))
    return saidas


def etl_local(diretorio: Path) -> dict[str, Any]:
    """Tamanhos e tabelas gold do job ETL rodado localmente (Parte B)."""
    def tamanho(p: Path) -> int:
        return sum(f.stat().st_size for f in p.rglob("*") if f.is_file())

    res: dict[str, Any] = {"bytes": {}}
    for camada in ("silver", "gold", "quarentena"):
        for sub in sorted((diretorio / camada).iterdir()):
            res["bytes"][f"{camada}/{sub.name}"] = tamanho(sub)
    res["particoes_ano_silver_events"] = sorted(
        p.name for p in (diretorio / "silver" / "events").iterdir() if p.is_dir()
    )
    res["particoes_mes_silver_events"] = len(list((diretorio / "silver" / "events").glob("ano=*/mes=*")))
    for tabela in ("receita_por_categoria", "funil_por_categoria"):
        df = pd.read_parquet(diretorio / "gold" / tabela)
        res[tabela] = json.loads(df.astype(str).to_json(orient="records", force_ascii=False))
    qual = list((diretorio / "relatorios" / "qualidade").glob("*.csv"))
    if qual:
        res["qualidade"] = pd.read_csv(qual[0]).to_dict(orient="records")
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--amostra", type=Path, required=True)
    ap.add_argument("--saidas-amostra", type=Path, required=True)
    ap.add_argument("--escala", type=Path)
    ap.add_argument("--saidas-escala", type=Path)
    ap.add_argument("--etl-escala", type=Path)
    ap.add_argument("--destino", type=Path, default=Path("docs/dados/numeros.json"))
    args = ap.parse_args()

    numeros: dict[str, Any] = {
        "amostra": {
            "inventario": inventario(args.amostra),
            "eventos": perfil_eventos(args.amostra),
            "ml": avaliar_ml(args.amostra),
            "sentimento": sentimento_x_rating(args.amostra, args.saidas_amostra / "sentiment.csv"),
            "saidas": ler_saidas(args.saidas_amostra),
        },
        "casos_lexico": casos_lexico(),
    }
    if args.escala:
        inv = inventario(args.escala)
        numeros["escala"] = {
            "inventario": inv,
            "eventos": perfil_eventos(args.escala),
            "ml": avaliar_ml(args.escala),
            "hdfs_events_jsonl": hdfs(inv["arquivos"]["events.jsonl"]["bytes"]),
        }
        if args.saidas_escala:
            numeros["escala"]["sentimento"] = sentimento_x_rating(args.escala, args.saidas_escala / "sentiment.csv")
            numeros["escala"]["saidas"] = ler_saidas(args.saidas_escala)
        if args.etl_escala:
            numeros["escala"]["etl_local"] = etl_local(args.etl_escala)
        ev = numeros["escala"]["eventos"]
        bpl = inv["arquivos"]["events.jsonl"]["bytes"] / inv["arquivos"]["events.jsonl"]["linhas"]
        tib = 2**40
        numeros["escala"]["derivados"] = {
            # Cenários hipotéticos calculados a partir do tamanho medido por evento.
            "eventos_por_segundo_se_5M_em_1_dia": round(ev["eventos"] / 86400, 2),
            "eventos_em_1_tib_jsonl": int(tib / bpl),
            "hdfs_1_tib": hdfs(tib),
            "parquet_sobre_jsonl_eventos_pct": round(
                inv["arquivos"]["events.parquet"]["bytes"] / inv["arquivos"]["events.jsonl"]["bytes"] * 100, 2),
            "jsonl_sobre_parquet_eventos_x": round(
                inv["arquivos"]["events.jsonl"]["bytes"] / inv["arquivos"]["events.parquet"]["bytes"], 2),
            "anos_cobertos_por_ts": round(ev["duracao_dias"] / 365.25, 2),
        }
        # Razão escala/amostra de bytes por arquivo (para extrapolações).
        numeros["escala_vs_amostra"] = {
            nome: round(inv["arquivos"][nome]["bytes"] / numeros["amostra"]["inventario"]["arquivos"][nome]["bytes"], 1)
            for nome in ARQUIVOS
        }

    args.destino.parent.mkdir(parents=True, exist_ok=True)
    args.destino.write_text(json.dumps(numeros, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"gravado {args.destino}")


if __name__ == "__main__":
    main()
