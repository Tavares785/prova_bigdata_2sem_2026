"""Estágio sql — receita por categoria com Spark SQL sobre DataFrames.

Os dois Parquet são lidos como DataFrames, registrados como views temporárias e
a regra de negócio é expressa numa única consulta SQL (join + filtro + group by).
O preço é convertido para DECIMAL(18,2) antes da soma, para o resultado ser exato
e independente da ordem de agregação entre partições.
"""
from __future__ import annotations

from pathlib import Path

from mercadofacil.io_utils import money, write_csv
from mercadofacil.spark_session import get_spark

REVENUE_BY_CATEGORY_SQL = """
SELECT   p.category                                          AS category,
         SUM(CAST(e.price AS DECIMAL(18, 2)))                 AS revenue
FROM     events e
JOIN     products p
  ON     e.product_id = p.product_id
WHERE    e.event_type = 'purchase'
GROUP BY p.category
ORDER BY p.category ASC
"""


def revenue_by_category(input_dir: Path) -> list[tuple[str, object]]:
    if not input_dir.is_dir():
        raise NotADirectoryError(f"o estágio sql espera um diretório: {input_dir}")
    spark = get_spark("sql")
    spark.read.parquet(str(input_dir / "events.parquet")).createOrReplaceTempView("events")
    spark.read.parquet(str(input_dir / "products.parquet")).createOrReplaceTempView("products")
    rows = spark.sql(REVENUE_BY_CATEGORY_SQL).collect()
    return [(r["category"], r["revenue"]) for r in rows]


def run(input_path: Path, output_path: Path) -> None:
    rows = ((cat, money(rev)) for cat, rev in revenue_by_category(input_path))
    write_csv(output_path, ["category", "revenue"], rows)
