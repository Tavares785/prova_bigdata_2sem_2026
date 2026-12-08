"""Gera os gráficos de docs/visualizacao.md a partir de resultados reais dos estágios.

Uso:  pip install -r docs/img/requirements-docs.txt
      python docs/img/gerar_visualizacoes.py <dir_saidas_amostra> <reviews.jsonl> <events_pequeno.jsonl> <products_pequeno.json>

Entradas:
  * dashboard_dataset.csv (estágio viz) e sentiment.csv (estágio nlp) da amostra;
  * reviews.jsonl da amostra (rating);
  * events.jsonl e products.json do volume pequeno (20 000 eventos) para o funil.
"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

SAIDA = Path(__file__).resolve().parent
COR = "#4C78A8"


def ler_csv(p: Path):
    return list(csv.DictReader(p.read_bytes().decode("utf-8").splitlines()))


def grafico_receita(dashboard: Path) -> Path:
    linhas = sorted(ler_csv(dashboard), key=lambda r: int(r["rank"]))
    cats = [r["category"] for r in linhas][::-1]
    rec = [float(r["revenue"]) for r in linhas][::-1]
    pct = [r["pct_share"] for r in linhas][::-1]
    fig, ax = plt.subplots(figsize=(8, 3.6), dpi=150)
    barras = ax.barh(cats, rec, color=COR)
    for b, v, p in zip(barras, rec, pct):
        ax.text(b.get_width() + max(rec) * 0.01, b.get_y() + b.get_height() / 2,
                f"{v:,.2f}  ({p}%)".replace(",", "X").replace(".", ",").replace("X", "."), va="center", fontsize=9)
    ax.set_xlim(0, max(rec) * 1.3)
    ax.set_xlabel("Receita (soma de price dos eventos purchase)")
    ax.set_title("Receita e participação por categoria (amostra, estágio viz)")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    destino = SAIDA / "receita_categoria.png"
    fig.savefig(destino, facecolor="white")
    plt.close(fig)
    return destino


def grafico_sentimento_rating(sentiment: Path, reviews: Path) -> Path:
    rating = {}
    for l in reviews.read_bytes().decode("utf-8").splitlines():
        if l.strip():
            r = json.loads(l)
            rating[r["review_id"]] = r["rating"]
    tab = defaultdict(Counter)
    for r in ler_csv(sentiment):
        tab[rating[r["review_id"]]][r["sentiment"]] += 1
    notas = [1, 2, 3, 4, 5]
    cores = {"neg": "#E45756", "neu": "#BAB0AC", "pos": "#54A24B"}
    fig, ax = plt.subplots(figsize=(7, 3.8), dpi=150)
    base = [0] * len(notas)
    for s in ("neg", "neu", "pos"):
        vals = [tab[n][s] for n in notas]
        ax.bar([str(n) for n in notas], vals, bottom=base, color=cores[s], label=s)
        base = [a + b for a, b in zip(base, vals)]
    for i, tot in enumerate(base):
        ax.text(i, tot + 0.1, str(tot), ha="center", fontsize=9)
    ax.set_ylim(0, max(base) * 1.25)
    ax.set_xlabel("rating (1 a 5)")
    ax.set_ylabel("nº de reviews")
    ax.set_title("Sentimento do léxico por rating (amostra, 15 reviews)")
    ax.legend(title="sentimento", frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    destino = SAIDA / "sentimento_rating.png"
    fig.savefig(destino, facecolor="white")
    plt.close(fig)
    return destino


def grafico_conversao(eventos: Path, produtos: Path) -> Path:
    cat = {p["product_id"]: p["category"] for p in json.loads(produtos.read_bytes().decode("utf-8"))}
    c = defaultdict(Counter)
    with open(eventos, "rb") as fh:
        for l in fh:
            if l.strip():
                e = json.loads(l)
                c[cat[e["product_id"]]][e["event_type"]] += 1
    cats = sorted(c, key=lambda k: c[k]["purchase"] / c[k]["view"])
    conv = [c[k]["purchase"] / c[k]["view"] * 100 for k in cats]
    fig, ax = plt.subplots(figsize=(7, 3.6), dpi=150)
    barras = ax.barh(cats, conv, color=COR)
    for b, v, k in zip(barras, conv, cats):
        ax.text(b.get_width() + 0.2, b.get_y() + b.get_height() / 2,
                f"{v:.2f}%  ({c[k]['purchase']}/{c[k]['view']})".replace(".", ","), va="center", fontsize=9)
    ax.set_xlim(0, max(conv) * 1.35)
    ax.set_xlabel("compras / views × 100")
    ax.set_title("Conversão de view em compra por categoria (20 000 eventos)")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    destino = SAIDA / "conversao_categoria.png"
    fig.savefig(destino, facecolor="white")
    plt.close(fig)
    return destino


if __name__ == "__main__":
    saidas, reviews, eventos, produtos = map(Path, sys.argv[1:5])
    for p in (grafico_receita(saidas / "dashboard_dataset.csv"),
              grafico_sentimento_rating(saidas / "sentiment.csv", reviews),
              grafico_conversao(eventos, produtos)):
        print(f"gerado: {p.name} {p.stat().st_size} bytes")
