"""Testes do job ETL: cada regra da silver e as duas tabelas gold.

Os dados sujos estão em aws-lab/job/fixtures/sujos/ (um caso por regra).
A gold também é conferida contra o estágio sql da Parte A, sobre a amostra.
"""

from __future__ import annotations

import shutil
from decimal import Decimal
from pathlib import Path

import pytest

import etl_mercadofacil as etl

RAIZ = Path(__file__).resolve().parents[2]
FIXTURES_SUJOS = RAIZ / "aws-lab" / "job" / "fixtures" / "sujos"
AMOSTRA = RAIZ / "data" / "amostra"


@pytest.fixture(scope="module")
def saida_sujos(spark, tmp_path_factory):
    """Roda o job uma vez sobre os dados sujos e devolve (pasta, contagens)."""
    saida = tmp_path_factory.mktemp("saida_sujos")
    contagens = etl.executar(spark, str(FIXTURES_SUJOS), str(saida))
    return saida, contagens


def _ler(spark, pasta: Path, camada: str, nome: str):
    return spark.read.parquet(str(pasta / camada / nome))


# ---------------------------------------------------------------- silver


def test_contagem_por_motivo_eventos(saida_sujos):
    _, contagens = saida_sujos
    assert contagens["events"] == {
        "aceito": 9,
        "campo_obrigatorio_nulo": 2,
        "event_id_duplicado": 2,
        "event_type_invalido": 2,
        "json_malformado": 1,
        "preco_invalido": 5,
        "produto_inexistente": 2,
        "tipo_invalido": 1,
        "ts_invalido": 1,
    }


def test_contagem_por_motivo_produtos(saida_sujos):
    _, contagens = saida_sujos
    assert contagens["products"] == {
        "aceito": 4,
        "campo_obrigatorio_nulo": 1,
        "preco_invalido": 1,
        "product_id_duplicado": 1,
        "tipo_invalido": 2,
    }


def test_contagem_por_motivo_reviews(saida_sujos):
    _, contagens = saida_sujos
    assert contagens["reviews"] == {
        "aceito": 3,
        "campo_obrigatorio_nulo": 1,
        "json_malformado": 1,
        "produto_inexistente": 1,
        "rating_fora_da_faixa": 2,
        "review_id_duplicado": 1,
        "tipo_invalido": 1,
    }


@pytest.mark.parametrize(
    "event_id, motivo",
    [
        ("evt-12", "tipo_invalido"),
        ("evt-13", "event_type_invalido"),
        ("evt-14", "event_type_invalido"),
        ("evt-15", "preco_invalido"),
        ("evt-16", "preco_invalido"),
        ("evt-17", "produto_inexistente"),
        ("evt-18", "produto_inexistente"),
        ("evt-19", "ts_invalido"),
        ("evt-20", "preco_invalido"),
        ("evt-23", "preco_invalido"),
    ],
)
def test_motivo_de_cada_evento(spark, saida_sujos, event_id, motivo):
    pasta, _ = saida_sujos
    linhas = _ler(spark, pasta, "quarentena", "events").filter(f"event_id = '{event_id}'").collect()
    assert [l["motivo"] for l in linhas] == [motivo]


def test_quarentena_guarda_valor_original_e_data(spark, saida_sujos):
    pasta, _ = saida_sujos
    q = _ler(spark, pasta, "quarentena", "events")
    assert {"motivo", "dt_processamento", "registro_original"} <= set(q.columns)
    linha = q.filter("event_id = 'evt-12'").first()
    assert linha["user_id"] == "abc"  # valor original, não o cast nulo
    malformada = q.filter("motivo = 'json_malformado'").first()
    assert malformada["registro_original"].startswith('{"event_id": "evt-9"')


def test_duplicata_mantem_primeira_ocorrencia_valida(spark, saida_sujos):
    pasta, _ = saida_sujos
    ev = _ler(spark, pasta, "silver", "events")
    precos = {r["event_id"]: r["price"] for r in ev.collect()}
    assert precos["evt-3"] == Decimal("45.25")  # a cópia com 999.00 foi para a quarentena
    assert precos["evt-25"] == Decimal("30.00")  # 1ª cópia inválida não "ocupa" a chave
    assert ev.count() == ev.select("event_id").distinct().count()


def test_silver_eventos_tipada_e_particionada(spark, saida_sujos):
    pasta, _ = saida_sujos
    ev = _ler(spark, pasta, "silver", "events")
    tipos = dict(ev.dtypes)
    assert tipos["user_id"] == "bigint"
    assert tipos["price"] == "decimal(12,2)"
    assert tipos["event_ts"] == "timestamp"
    assert sorted((r["ano"], r["mes"]) for r in ev.select("ano", "mes").distinct().collect()) == [(2024, 1), (2025, 3)]


def test_silver_reviews_aceita_texto_nulo(spark, saida_sujos):
    pasta, _ = saida_sujos
    rev = _ler(spark, pasta, "silver", "reviews")
    assert sorted(r["review_id"] for r in rev.collect()) == ["rev-1", "rev-10", "rev-2"]
    assert dict(rev.dtypes)["rating"] == "int"


# ------------------------------------------------------------------ gold


def test_gold_receita_por_categoria(spark, saida_sujos):
    pasta, _ = saida_sujos
    linhas = _ler(spark, pasta, "gold", "receita_por_categoria").orderBy("category").collect()
    assert [(l["category"], l["revenue"]) for l in linhas] == [
        ("casa", Decimal("79.90")),
        ("eletronicos", Decimal("210.50")),
        ("livros", Decimal("45.25")),
        ("moda", Decimal("30.00")),
    ]


def test_gold_funil_por_categoria(spark, saida_sujos):
    pasta, _ = saida_sujos
    linhas = {l["category"]: l.asDict() for l in _ler(spark, pasta, "gold", "funil_por_categoria").collect()}
    assert linhas["casa"] == {
        "category": "casa", "views": 1, "add_to_cart": 1, "purchases": 1,
        "taxa_carrinho_pct": Decimal("100.00"), "taxa_conversao_pct": Decimal("100.00"),
        "ticket_medio": Decimal("79.90"),
    }
    assert linhas["eletronicos"]["ticket_medio"] == Decimal("105.25")
    assert linhas["eletronicos"]["taxa_conversao_pct"] == Decimal("200.00")
    # Sem views: a taxa não é calculável, fica nula em vez de dividir por zero.
    assert linhas["livros"]["views"] == 0
    assert linhas["livros"]["taxa_conversao_pct"] is None


# --------------------------------------- comparação com o estágio sql (Parte A)


def _montar_raw(origem: Path, destino: Path) -> Path:
    """Copia arquivos planos do gerador para o layout raw/<base>/<formato>/."""
    for arquivo, subpasta in (
        ("events.jsonl", "events/jsonl"),
        ("products.json", "products/json"),
        ("reviews.jsonl", "reviews/jsonl"),
    ):
        (destino / subpasta).mkdir(parents=True, exist_ok=True)
        shutil.copy(origem / arquivo, destino / subpasta / arquivo)
    return destino


def test_gold_igual_ao_estagio_sql_na_amostra(spark, tmp_path):
    from mercadofacil.estagios import sql
    from mercadofacil.saida import fmt2

    raw = _montar_raw(AMOSTRA, tmp_path / "raw")
    contagens = etl.executar(spark, str(raw), str(tmp_path / "saida"))

    # Dados do gerador são limpos: nada pode ir para a quarentena.
    for base, por_motivo in contagens.items():
        assert set(por_motivo) == {"aceito"}, (base, por_motivo)

    esperado = [
        (c, fmt2(r)) for c, r in sql.receita_por_categoria(spark, AMOSTRA / "events.parquet", AMOSTRA / "products.parquet")
    ]
    gold = spark.read.parquet(str(tmp_path / "saida" / "gold" / "receita_por_categoria")).orderBy("category")
    obtido = [(l["category"], f"{l['revenue']:.2f}") for l in gold.collect()]
    assert obtido == esperado
