"""Estágio rdd — receita por usuário com a API de baixo nível do Spark (RDD).

Transformações (preguiçosas): textFile -> filter -> map -> filter -> map ->
reduceByKey -> sortByKey. Ação (dispara o job): collect.

A soma usa ``Decimal`` construído a partir do texto do preço: como os preços têm
2 casas, a soma é exata e não depende da ordem em que as partições são combinadas
(com ``float`` ela poderia variar na última casa conforme o particionamento).
"""
from __future__ import annotations

import json
from decimal import Decimal
from operator import add
from pathlib import Path

from mercadofacil.io_utils import money, resolve_file, write_csv
from mercadofacil.spark_session import get_spark


def revenue_by_user(src: Path) -> list[tuple[int, Decimal]]:
    sc = get_spark("rdd").sparkContext
    lines = sc.textFile(str(src))
    result = (
        lines.filter(lambda line: line.strip() != "")                 # transformação
        .map(json.loads)                                              # transformação
        .filter(lambda e: e.get("event_type") == "purchase")          # transformação
        .map(lambda e: (int(e["user_id"]), Decimal(str(e["price"]))))  # transformação
        .reduceByKey(add)                                             # transformação (shuffle)
        .sortByKey(ascending=True)                                    # transformação (ordenação numérica)
        .collect()                                                    # ação
    )
    return result


def run(input_path: Path, output_path: Path) -> None:
    src = resolve_file(input_path, "events.jsonl")
    rows = ((user_id, money(revenue)) for user_id, revenue in revenue_by_user(src))
    write_csv(output_path, ["user_id", "revenue"], rows)
