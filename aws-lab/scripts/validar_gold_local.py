"""Mostra o resultado da execução local e confere a gold com o estágio sql.

Uso:
    python3 aws-lab/scripts/validar_gold_local.py --saida <dir> [--csv-sql <revenue_by_category.csv>]

Lê os Parquet com pyarrow (sem Spark) e, quando recebe o CSV do estágio sql
da Parte A, compara categoria a categoria com 2 casas decimais. Sai com
código 1 se houver diferença.
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import pyarrow.parquet as pq


def ler_parquet(pasta: Path) -> list[dict]:
    return pq.read_table(pasta).to_pylist()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--saida", required=True, type=Path)
    parser.add_argument("--csv-sql", type=Path)
    args = parser.parse_args()

    relatorio = next((args.saida / "relatorios" / "qualidade").glob("*.csv"))
    print("\n== Qualidade (base, motivo, quantidade)")
    with open(relatorio, encoding="utf-8") as arq:
        for linha in csv.DictReader(arq):
            print(f"  {linha['base']:<9} {linha['motivo']:<24} {linha['quantidade']:>10}")

    gold = sorted(ler_parquet(args.saida / "gold" / "receita_por_categoria"), key=lambda r: r["category"])
    print("\n== gold.receita_por_categoria")
    for r in gold:
        print(f"  {r['category']:<12} {r['revenue']:>15.2f}")

    print("\n== gold.funil_por_categoria")
    for r in sorted(ler_parquet(args.saida / "gold" / "funil_por_categoria"), key=lambda r: r["category"]):
        print(
            f"  {r['category']:<12} views={r['views']:<8} carrinho={r['add_to_cart']:<8} "
            f"compras={r['purchases']:<8} conv={r['taxa_conversao_pct']}% ticket={r['ticket_medio']}"
        )

    if args.csv_sql is None:
        return 0

    with open(args.csv_sql, encoding="utf-8") as arq:
        esperado = [(l["category"], l["revenue"]) for l in csv.DictReader(arq)]
    obtido = [(r["category"], f"{r['revenue']:.2f}") for r in gold]
    if obtido == esperado:
        print(f"\nOK: gold.receita_por_categoria igual ao estágio sql ({len(esperado)} categorias).")
        return 0
    print("\nDIFERENÇA entre a gold e o estágio sql:")
    print(f"  gold: {obtido}\n  sql:  {esperado}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
