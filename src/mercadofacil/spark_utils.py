"""Criacao de SparkSession e SparkContext locais.

O ``pyspark`` e importado dentro das funcoes: a CLI e os estagios que nao usam
Spark (wordcount, nosql, ml, nlp, dw, viz) nao pagam o custo de importa-lo.

A VM do Docker Desktop tem cerca de 3,96 GB de RAM, entao o driver usa 1 GB e a
interface web fica desligada. A escala completa nao roda localmente (Glue).
"""
from __future__ import annotations

from typing import Dict

MEMORIA_DRIVER = "1g"
PARTICOES_SHUFFLE = 4


def configuracao(nome: str = "mercadofacil") -> Dict[str, str]:
    """Configuracao comum (``spark.*``) para execucao local e offline."""
    return {
        "spark.app.name": nome,
        "spark.ui.enabled": "false",
        "spark.driver.memory": MEMORIA_DRIVER,
        "spark.driver.bindAddress": "127.0.0.1",
        "spark.driver.host": "127.0.0.1",
        "spark.sql.shuffle.partitions": str(PARTICOES_SHUFFLE),
        "spark.sql.session.timeZone": "UTC",
        "spark.default.parallelism": str(PARTICOES_SHUFFLE),
    }


def criar_sessao(nome: str = "mercadofacil"):
    """Cria (ou reaproveita) uma ``SparkSession`` local. Usada por stream, sql e pipeline."""
    from pyspark.sql import SparkSession

    construtor = SparkSession.builder.master("local[*]")
    for chave, valor in configuracao(nome).items():
        construtor = construtor.config(chave, valor)
    sessao = construtor.getOrCreate()
    sessao.sparkContext.setLogLevel("ERROR")
    return sessao


def criar_contexto(nome: str = "mercadofacil"):
    """Cria (ou reaproveita) um ``SparkContext`` local, sem ``SparkSession``.

    Usado pelo estagio ``rdd``, que deve ficar na API de baixo nivel.
    """
    from pyspark import SparkConf, SparkContext

    conf = SparkConf().setMaster("local[*]")
    for chave, valor in configuracao(nome).items():
        conf = conf.set(chave, valor)
    contexto = SparkContext.getOrCreate(conf)
    contexto.setLogLevel("ERROR")
    return contexto
