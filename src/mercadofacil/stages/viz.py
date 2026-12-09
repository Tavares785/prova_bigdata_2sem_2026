"""Estágio viz — dataset do dashboard com participação percentual."""
from __future__ import annotations

from pathlib import Path

from mercadofacil.io_utils import money, read_csv, resolve_file, write_csv


def build_dashboard(rows: list[dict[str, str]]) -> list[tuple[str, str, int, str]]:
    total = sum(float(r["revenue"]) for r in rows)
    out = []
    for r in rows:
        revenue = float(r["revenue"])
        share = revenue / total * 100 if total else 0.0
        out.append((r["category"], money(revenue), int(r["rank"]), money(share)))
    return sorted(out, key=lambda t: t[2])


def run(input_path: Path, output_path: Path) -> None:
    src = resolve_file(input_path, "top_categories.csv")
    write_csv(output_path, ["category", "revenue", "rank", "pct_share"],
              build_dashboard(read_csv(src)))
