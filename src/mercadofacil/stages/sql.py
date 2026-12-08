"""Estágio ``sql``: receita por categoria com a API estruturada do Spark e consulta SQL."""
from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from typing import List, Optional, Tuple

from ..io_utils import EntradaInexistente, dois_decimais, escrever_csv
from ..spark_utils import criar_sessao

CABECALHO = ["category", "revenue"]

CONSULTA = """
SELECT p.category AS category,
       SUM(CAST(e.price AS DECIMAL(18, 2))) AS revenue
FROM events e
JOIN products p ON e.product_id = p.product_id
WHERE e.event_type = 'purchase'
GROUP BY p.category
ORDER BY p.category
"""


def receita_por_categoria(diretorio: Path, spark=None) -> List[Tuple[str, Decimal]]:
    spark = spark or criar_sessao("mercadofacil-sql")
    for nome in ("events.parquet", "products.parquet"):
        if not (diretorio / nome).exists():
            raise EntradaInexistente(f"arquivo '{nome}' nao encontrado em '{diretorio}'")
    spark.read.parquet(str(diretorio / "events.parquet")).createOrReplaceTempView("events")
    spark.read.parquet(str(diretorio / "products.parquet")).createOrReplaceTempView("products")
    return [(r["category"], r["revenue"]) for r in spark.sql(CONSULTA).collect()]


def executar(entrada: Path, saida: Optional[Path], opcoes: dict) -> None:
    if not Path(entrada).is_dir():
        raise EntradaInexistente("a entrada do estagio sql deve ser um diretorio com events.parquet e products.parquet")
    linhas = receita_por_categoria(Path(entrada))
    escrever_csv(saida, CABECALHO, [(c, dois_decimais(r)) for c, r in linhas])