"""Mostra o conteúdo das camadas gravadas pelo job (execução local).

Uso: python aws-lab/scripts/inspecionar_lake.py <output_path>
"""
import sys
from pathlib import Path

import pandas as pd

pd.set_option("display.width", 160)
pd.set_option("display.max_columns", 20)


def show(title: str, path: Path, n: int = 10) -> None:
    if not path.exists():
        print(f"\n== {title}: (ausente)")
        return
    df = pd.read_parquet(path)
    print(f"\n== {title} ({len(df)} linhas) — {path}")
    print(df.head(n).to_string(index=False))


def main(out: str) -> None:
    base = Path(out)
    show("silver/events", base / "silver" / "events", 5)
    show("quarentena", base / "quarentena", 50)
    for t in ("receita_por_categoria", "funil_por_categoria", "receita_mensal"):
        show(f"gold/{t}", base / "gold" / t, 12)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "out/lake")
