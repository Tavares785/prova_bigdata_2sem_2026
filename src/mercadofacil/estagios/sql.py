"""Estágio sql: receita por categoria com DataFrames + Spark SQL.

Os dois Parquet viram DataFrames registrados como views temporárias, e o
join, o filtro e a agregação são escritos em SQL (spark.sql).

Saída: revenue_by_category.csv com category,revenue, ordenado por category.
"""

from __future__ import annotations

import logging
from pathlib import Path

from pyspark.sql import SparkSession

from mercadofacil.saida import escrever_csv, fmt2
from mercadofacil.spark_util import criar_sessao

LOG = logging.getLogger(__name__)

CONSULTA_RECEITA_POR_CATEGORIA = """
    SELECT p.category    AS category,
           SUM(e.price)  AS revenue
    FROM events AS e
    JOIN products AS p
      ON e.product_id = p.product_id
    WHERE e.event_type = 'purchase'
    GROUP BY p.category
    ORDER BY p.category ASC
"""


def localizar_entradas(diretorio: Path) -> tuple[Path, Path]:
    """Confere que o diretório tem events.parquet e products.parquet."""
    if not diretorio.is_dir():
        raise NotADirectoryError(f"o estágio sql espera um diretório: {diretorio}")
    eventos = diretorio / "events.parquet"
    produtos = diretorio / "products.parquet"
    for caminho in (eventos, produtos):
        if not caminho.exists():
            raise FileNotFoundError(f"arquivo ausente: {caminho}")
    return eventos, produtos


def receita_por_categoria(spark: SparkSession, eventos: Path, produtos: Path) -> list[tuple[str, float]]:
    """Registra as views e executa a consulta SQL."""
    spark.read.parquet(str(eventos.resolve())).createOrReplaceTempView("events")
    spark.read.parquet(str(produtos.resolve())).createOrReplaceTempView("products")
    linhas = spark.sql(CONSULTA_RECEITA_POR_CATEGORIA).collect()
    return [(linha["category"], float(linha["revenue"])) for linha in linhas]


def executar(entrada: Path, saida: Path) -> None:
    """Lê o diretório com os Parquet e grava revenue_by_category.csv."""
    eventos, produtos = localizar_entradas(Path(entrada))
    spark = criar_sessao("sql")
    resultado = receita_por_categoria(spark, eventos, produtos)
    LOG.info("%d categorias com receita", len(resultado))
    escrever_csv(
        saida,
        ["category", "revenue"],
        ((categoria, fmt2(receita)) for categoria, receita in resultado),
    )
