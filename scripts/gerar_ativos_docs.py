"""Gera o diagrama de arquitetura e gráficos a partir dos resultados locais."""

from __future__ import annotations

import argparse
import csv
import json
import os
from collections import Counter, defaultdict
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def draw_architecture(output_dir: Path) -> None:
    fig, axis = plt.subplots(figsize=(16, 8))
    axis.set_xlim(0, 16)
    axis.set_ylim(0, 8)
    axis.axis("off")

    def box(x, y, width, height, title, detail, color):
        patch = FancyBboxPatch(
            (x, y),
            width,
            height,
            boxstyle="round,pad=0.08,rounding_size=0.12",
            linewidth=1.5,
            edgecolor="#243447",
            facecolor=color,
        )
        axis.add_patch(patch)
        axis.text(
            x + width / 2,
            y + height * 0.62,
            title,
            ha="center",
            va="center",
            fontsize=10,
            weight="bold",
        )
        axis.text(
            x + width / 2,
            y + height * 0.30,
            detail,
            ha="center",
            va="center",
            fontsize=8,
            wrap=True,
        )

    def arrow(start, end):
        axis.annotate(
            "",
            xy=end,
            xytext=start,
            arrowprops={"arrowstyle": "->", "lw": 1.8, "color": "#40566f"},
        )

    axis.text(0.35, 7.55, "Fluxo local (Docker / execução sem rede)", fontsize=12, weight="bold")
    box(0.4, 5.85, 2.2, 1.0, "Dados sintéticos", "JSONL · JSON · Parquet · TXT", "#e7f0ff")
    box(3.2, 5.85, 2.0, 1.0, "run.sh", "11 estágios", "#edf5ff")
    box(5.9, 5.85, 2.5, 1.0, "Processamento", "Spark · pandas · Python", "#e5f5ec")
    box(9.1, 5.85, 2.2, 1.0, "Artefatos", "CSV · JSON", "#fff4db")
    box(12.0, 5.85, 2.8, 1.0, "API HTTP", "ThreadingHTTPServer", "#f7eaff")
    arrow((2.6, 6.35), (3.15, 6.35))
    arrow((5.2, 6.35), (5.85, 6.35))
    arrow((8.4, 6.35), (9.05, 6.35))
    arrow((11.3, 6.35), (11.95, 6.35))

    axis.text(0.35, 4.65, "Fluxo de escala (AWS Academy Learner Lab · us-east-1)", fontsize=12, weight="bold")
    box(0.4, 2.55, 2.1, 1.15, "Origem local", "Gerador escala\n5 milhões de eventos", "#e7f0ff")
    box(3.0, 2.55, 2.0, 1.15, "Amazon S3", "raw/", "#fff4db")
    box(5.5, 2.55, 2.0, 1.15, "AWS Glue 4.0", "validar e tipar", "#e5f5ec")
    box(8.0, 3.15, 2.2, 1.0, "S3 silver/", "Parquet validado", "#e7f0ff")
    box(8.0, 1.85, 2.2, 1.0, "S3 quarentena/", "Parquet + motivo", "#ffe9e6")
    box(10.8, 2.55, 2.0, 1.15, "S3 gold/", "receita · funil\ncompras", "#e7f0ff")
    box(13.4, 2.55, 2.0, 1.15, "Catálogo / Athena", "Crawler + SQL", "#f7eaff")
    arrow((2.5, 3.12), (2.95, 3.12))
    arrow((5.0, 3.12), (5.45, 3.12))
    arrow((7.5, 3.25), (7.95, 3.55))
    arrow((7.5, 2.95), (7.95, 2.35))
    arrow((10.2, 3.55), (10.75, 3.2))
    arrow((10.2, 2.35), (10.75, 2.9))
    arrow((12.8, 3.12), (13.35, 3.12))
    axis.text(
        0.4,
        0.8,
        "Terraform provisiona bucket privado, Glue Catalog, job e crawler com a LabRole existente; "
        "a API permanece local.",
        fontsize=9,
        color="#34495e",
    )
    fig.tight_layout()
    fig.savefig(output_dir / "arquitetura.png", dpi=160, bbox_inches="tight")
    fig.savefig(output_dir / "arquitetura.svg", bbox_inches="tight")
    plt.close(fig)


def draw_charts(results_dir: Path, output_dir: Path, reviews_path: Path) -> None:
    revenue_rows = _read_csv(results_dir / "revenue_by_category.csv")
    categories = [row["category"] for row in revenue_rows]
    revenues = [float(row["revenue"]) for row in revenue_rows]

    fig, axis = plt.subplots(figsize=(9, 5))
    bars = axis.bar(categories, revenues, color="#3b82a0")
    axis.set_title("Receita de compras por categoria")
    axis.set_xlabel("Categoria")
    axis.set_ylabel("Receita (R$)")
    axis.grid(axis="y", alpha=0.25)
    axis.bar_label(bars, fmt="R$ %.2f", padding=3, fontsize=8)
    fig.tight_layout()
    fig.savefig(output_dir / "receita_por_categoria.png", dpi=160)
    fig.savefig(output_dir / "receita_por_categoria.svg")
    plt.close(fig)

    sentiment_rows = {
        row["review_id"]: row["sentiment"]
        for row in _read_csv(results_dir / "sentiment.csv")
    }
    counts: dict[str, Counter[int]] = defaultdict(Counter)
    with reviews_path.open(encoding="utf-8") as source:
        for line in source:
            review = json.loads(line)
            sentiment = sentiment_rows[review["review_id"]]
            counts[sentiment][int(review["rating"])] += 1

    sentiments = ("neg", "neu", "pos")
    ratings = (1, 2, 3, 4, 5)
    matrix = [[counts[sentiment][rating] for rating in ratings] for sentiment in sentiments]
    fig, axis = plt.subplots(figsize=(8, 4.5))
    image = axis.imshow(matrix, cmap="Blues", aspect="auto")
    axis.set_xticks(range(len(ratings)), labels=ratings)
    axis.set_yticks(range(len(sentiments)), labels=sentiments)
    axis.set_xlabel("Nota da avaliação (rating)")
    axis.set_ylabel("Sentimento pelo léxico")
    axis.set_title("Sentimento calculado versus nota")
    for row_index, row in enumerate(matrix):
        for column_index, value in enumerate(row):
            axis.text(column_index, row_index, str(value), ha="center", va="center")
    fig.colorbar(image, ax=axis, label="Quantidade de avaliações")
    fig.tight_layout()
    fig.savefig(output_dir / "sentimento_vs_rating.png", dpi=160)
    fig.savefig(output_dir / "sentimento_vs_rating.svg")
    plt.close(fig)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--resultados", type=Path, required=True)
    parser.add_argument("--reviews", type=Path, default=Path("data/amostra/reviews.jsonl"))
    parser.add_argument("--saida", type=Path, default=Path("docs/img"))
    args = parser.parse_args()
    args.saida.mkdir(parents=True, exist_ok=True)
    draw_architecture(args.saida)
    draw_charts(args.resultados, args.saida, args.reviews)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
