import argparse
import csv
import os
from decimal import Decimal, ROUND_HALF_UP


def ler(caminho):
    if os.path.isdir(caminho):
        caminho = os.path.join(caminho, "top_categories.csv")
    with open(caminho, newline="", encoding="utf-8") as f:
        linhas = list(csv.DictReader(f))
    if not linhas:
        raise ValueError("Entrada vazia")
    return [(r["category"], Decimal(r["revenue"]), int(r["rank"])) for r in linhas]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--input", required=True)
    p.add_argument("--output", required=True)
    a = p.parse_args()

    rows = ler(a.input)
    total = sum((r[1] for r in rows), Decimal("0"))
    if total == 0:
        raise ValueError("Soma das receitas zero")
    rows.sort(key=lambda r: r[2])

    pasta = os.path.dirname(a.output)
    if pasta:
        os.makedirs(pasta, exist_ok=True)

    with open(a.output, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["category", "revenue", "rank", "pct_share"])
        for cat, rev, rk in rows:
            pct = (rev / total * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            w.writerow([cat, f"{rev:.2f}", rk, f"{pct:.2f}"])


if __name__ == "__main__":
    main()
