"""Configuração dos testes da Parte B (rodam sem AWS, com Spark local)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
JOB = RAIZ / "aws-lab" / "job"

# O job é um script solto (é assim que o Glue o recebe), e o estágio sql da
# Parte A está em src/. Os dois entram no caminho de importação.
for caminho in (JOB, RAIZ / "src"):
    if str(caminho) not in sys.path:
        sys.path.insert(0, str(caminho))


@pytest.fixture(scope="session")
def spark():
    import os

    from pyspark.sql import SparkSession

    os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")

    sessao = (
        SparkSession.builder.appName("testes-parte-b")
        .master("local[2]")
        .config("spark.sql.shuffle.partitions", "4")
        .config("spark.ui.enabled", "false")
        # Container sem rede: não depende de resolver o nome da máquina.
        .config("spark.driver.host", "127.0.0.1")
        .config("spark.driver.bindAddress", "127.0.0.1")
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )
    sessao.sparkContext.setLogLevel("ERROR")
    yield sessao
    sessao.stop()
