"""Estágio rdd: receita por usuário usando SOMENTE a API RDD do Spark.

A API estruturada (tabelas/colunas) não é usada: o arquivo é lido com sparkContext.textFile e
processado com transformações (map, filter, reduceByKey, sortByKey) e
uma ação final (collect).

Saída: revenue_by_user.csv com user_id,revenue, ordenado por user_id numérico.
"""

from __future__ import annotations

import json
import logging
from operator import add
from pathlib import Path

from pyspark import RDD

from mercadofacil.saida import escrever_csv, fmt2
from mercadofacil.spark_util import criar_sessao

LOG = logging.getLogger(__name__)


def receita_por_usuario(linhas: RDD) -> RDD:
    """Monta o plano RDD: texto JSON -> (user_id, price) das compras -> soma.

    Transformações são preguiçosas: nada é executado até uma ação.
    """
    return (
        linhas.filter(lambda linha: linha.strip() != "")
        .map(json.loads)
        .filter(lambda evento: evento.get("event_type") == "purchase")
        .map(lambda evento: (int(evento["user_id"]), float(evento["price"])))
        .reduceByKey(add)
        .sortByKey(ascending=True)
    )


def executar(entrada: Path, saida: Path) -> None:
    """Lê events.jsonl e grava revenue_by_user.csv."""
    contexto = criar_sessao("rdd").sparkContext
    linhas = contexto.textFile(str(Path(entrada).resolve()))
    # Ação: traz para o driver o resultado já agregado (uma linha por usuário).
    resultado = receita_por_usuario(linhas).collect()
    LOG.info("%d usuários com compra", len(resultado))
    escrever_csv(
        saida,
        ["user_id", "revenue"],
        ((user_id, fmt2(receita)) for user_id, receita in resultado),
    )
