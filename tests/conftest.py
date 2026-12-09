"""Fixtures compartilhadas pelos testes."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
AMOSTRA = RAIZ / "data" / "amostra"
RUN_SH = RAIZ / "run.sh"

# Permite "import mercadofacil" sem instalar o pacote.
sys.path.insert(0, str(RAIZ / "src"))


@pytest.fixture(scope="session")
def amostra() -> Path:
    """Diretório da amostra oficial (seed 42). Somente leitura."""
    return AMOSTRA


@pytest.fixture(scope="session")
def spark():
    """Uma única sessão Spark para todos os testes (startup é caro)."""
    from mercadofacil.spark_util import criar_sessao, encerrar_sessao

    sessao = criar_sessao("testes")
    yield sessao
    encerrar_sessao()


@pytest.fixture(scope="session")
def saidas_amostra(tmp_path_factory, spark) -> Path:
    """Roda todos os estágios uma vez sobre a amostra, encadeados como na correção."""
    from mercadofacil.estagios import dw, ml, nlp, nosql, rdd, sql, stream, viz, wordcount

    destino = tmp_path_factory.mktemp("saidas")
    wordcount.executar(AMOSTRA / "titles.txt", destino / "wordcount.csv")
    stream.executar(AMOSTRA / "events.jsonl", destino / "event_counts.csv")
    nosql.executar(AMOSTRA / "products.json", destino / "catalog_query.json")
    rdd.executar(AMOSTRA / "events.jsonl", destino / "revenue_by_user.csv")
    sql.executar(AMOSTRA, destino / "revenue_by_category.csv")
    ml.executar(AMOSTRA / "features.parquet", destino / "ml_metrics.json")
    nlp.executar(AMOSTRA / "reviews.jsonl", destino / "sentiment.csv")
    dw.executar(destino / "revenue_by_category.csv", destino / "top_categories.csv")
    viz.executar(destino / "top_categories.csv", destino / "dashboard_dataset.csv")
    return destino
