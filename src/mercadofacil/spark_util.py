"""Criação da sessão Spark em modo local, rápida e silenciosa.

Todos os estágios Spark (stream, rdd, sql) usam esta função. A sessão é
criada com getOrCreate, então o estágio pipeline reaproveita a mesma JVM
entre os estágios e paga o tempo de startup uma única vez.
"""

from __future__ import annotations

import logging
import os
import sys
import tempfile
from pathlib import Path

from pyspark.sql import SparkSession

LOG = logging.getLogger(__name__)

# Arquivo de configuração do log4j2 que deixa só erros na saída.
_LOG4J = Path(__file__).with_name("log4j2.properties")


def criar_sessao(nome_app: str = "mercadofacil") -> SparkSession:
    """Cria (ou reaproveita) uma SparkSession local[*] sem UI e sem rede."""
    # O worker Python precisa ser o mesmo interpretador do driver.
    os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
    os.environ.setdefault("PYSPARK_DRIVER_PYTHON", sys.executable)
    # Evita que o Spark tente resolver o hostname da máquina (container sem rede).
    os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")

    dir_trabalho = Path(tempfile.gettempdir()) / "mercadofacil-spark"
    # as_uri() codifica espaços: as opções Java são separadas por espaço.
    opcoes_java = f"-Dlog4j.configurationFile={_LOG4J.resolve().as_uri()}"

    LOG.info("iniciando Spark local para %s", nome_app)
    sessao = (
        SparkSession.builder.appName(nome_app)
        .master("local[*]")
        .config("spark.driver.host", "127.0.0.1")
        .config("spark.driver.bindAddress", "127.0.0.1")
        .config("spark.ui.enabled", "false")
        .config("spark.ui.showConsoleProgress", "false")
        # Amostra pequena: 200 partições de shuffle (padrão) só gerariam overhead.
        .config("spark.sql.shuffle.partitions", "4")
        .config("spark.default.parallelism", "4")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.warehouse.dir", str(dir_trabalho / "warehouse"))
        .config("spark.local.dir", str(dir_trabalho / "local"))
        .config("spark.driver.extraJavaOptions", opcoes_java)
        .getOrCreate()
    )
    sessao.sparkContext.setLogLevel("ERROR")
    return sessao


def encerrar_sessao() -> None:
    """Para a sessão ativa, se houver."""
    ativa = SparkSession.getActiveSession()
    if ativa is not None:
        ativa.stop()
