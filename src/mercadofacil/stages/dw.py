"""Estágio dw — top 5 categorias por receita, com ranking."""
from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from mercadofacil.io_utils import money, read_csv, resolve_file, write_csv

TOP_N = 5


def rank_categories(rows: list[dict[str, str]], top_n: int = TOP_N) -> list[tuple[str, Decimal, int]]:
    parsed = [(r["category"], Decimal(r["revenue"])) for r in rows]
    # Maior receita primeiro; empate de receita: category crescente.
    parsed.sort(key=lambda t: (-t[1], t[0]))
    return [(cat, rev, rank) for rank, (cat, rev) in enumerate(parsed[:top_n], start=1)]


def run(input_path: Path, output_path: Path) -> None:
    src = resolve_file(input_path, "revenue_by_category.csv")
    ranked = rank_categories(read_csv(src))
    write_csv(output_path, ["category", "revenue", "rank"],
              ((cat, money(rev), rank) for cat, rev, rank in ranked))
