"""Estágio ``rdd``: receita por usuário na API de mais baixo nível do Spark.

Usa apenas ``SparkContext`` e RDDs (transformações ``map``/``filter``/``reduceByKey``/
``sortByKey`` e ação ``collect``). Não importa ``pyspark.sql`` nem cria ``SparkSession``.
"""
from __future__ import annotations

import json
from decimal import Decimal
from operator import add
from pathlib import Path
from typing import List, Optional, Tuple

from ..io_utils import dois_decimais, escrever_csv, resolver_entrada
from ..spark_utils import criar_contexto

ARQUIVO_ENTRADA = "events.jsonl"
CABECALHO = ["user_id", "revenue"]


def receita_por_usuario(caminho: Path, sc=None) -> List[Tuple[int, Decimal]]:
    sc = sc or criar_contexto("mercadofacil-rdd")
    return (
        sc.textFile(str(caminho))
        .filter(lambda linha: linha.strip() != "")
        .map(json.loads)
        .filter(lambda e: e["event_type"] == "purchase")
        .map(lambda e: (int(e["user_id"]), Decimal(str(e["price"]))))
        .reduceByKey(add)
        .sortByKey()
        .collect()
    )


def executar(entrada: Path, saida: Optional[Path], opcoes: dict) -> None:
    arquivo = resolver_entrada(entrada, ARQUIVO_ENTRADA)
    pares = receita_por_usuario(arquivo)
    escrever_csv(saida, CABECALHO, [(u, dois_decimais(r)) for u, r in pares])