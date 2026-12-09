"""Gera os gráficos de docs/visualizacao.md a partir das saídas do pipeline.

Uso:
  python scripts/gerar_graficos.py --resultados out_escala --dados aws-lab/data/escala --saida docs/img

--resultados: diretório com as saídas dos estágios (dashboard_dataset.csv, sentiment.csv)
--dados:      diretório do dataset (events.parquet, products.parquet, reviews.jsonl)

Requer matplotlib (não faz parte do ambiente de correção: os gráficos são
artefatos de documentação, não um estágio).
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pyarrow.compute as pc  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402

# Paleta (instância de referência validada da skill de dataviz).
BLUE = "#257de0"
RED = "#ec4647"
NEUTRAL = "#bdbdbd"
INK = "#191919"
INK_2 = "#666666"
GRID = "#e7e7e7"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 11,
    "axes.edgecolor": GRID,
    "axes.labelcolor": INK_2,
    "axes.titlecolor": INK,
    "axes.titlesize": 14,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "xtick.color": INK_2,
    "ytick.color": INK,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})


def _style(ax, grid_axis="x"):
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.grid(axis=grid_axis, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)


def _titulos(ax, titulo: str, subtitulo: str) -> None:
    """Título e subtítulo alinhados à esquerda, sem sobreposição."""
    ax.set_title(titulo, pad=30)
    ax.text(0, 1.025, subtitulo, transform=ax.transAxes, color=INK_2, fontsize=10, va="bottom")


def _brl(v: float) -> str:
    return f"R$ {v / 1e6:,.1f} mi".replace(",", "X").replace(".", ",").replace("X", ".")


def grafico_receita(resultados: Path, saida: Path) -> dict:
    rows = list(csv.DictReader((resultados / "dashboard_dataset.csv").open(encoding="utf-8")))
    rows.sort(key=lambda r: int(r["rank"]), reverse=True)  # maior no topo
    cats = [r["category"] for r in rows]
    rev = [float(r["revenue"]) for r in rows]
    pct = [float(r["pct_share"]) for r in rows]

    fig, ax = plt.subplots(figsize=(9, 4.2))
    bars = ax.barh(cats, rev, color=BLUE, height=0.55)
    for b, v, p in zip(bars, rev, pct):
        ax.text(b.get_width() * 1.005, b.get_y() + b.get_height() / 2,
                f"{_brl(v)}  ·  {p:.2f}%",
                va="center", ha="left", color=INK, fontsize=10)
    ax.set_xlim(0, max(rev) * 1.28)
    ax.xaxis.set_major_formatter(lambda x, _: _brl(x))
    _style(ax)
    _titulos(ax, "Receita por categoria — dataset em escala (5 milhões de eventos)", "Soma do preço dos eventos purchase; rótulo = receita e participação no total")
    fig.tight_layout()
    fig.savefig(saida / "receita_por_categoria.png", dpi=150)
    plt.close(fig)
    return {c: {"revenue": v, "pct": p} for c, v, p in zip(cats, rev, pct)}


def grafico_funil(dados: Path, saida: Path) -> dict:
    ev = pq.read_table(dados / "events.parquet", columns=["product_id", "event_type"])
    pr = pq.read_table(dados / "products.parquet", columns=["product_id", "category"])
    joined = ev.join(pr, "product_id")
    counts = joined.group_by(["category", "event_type"]).aggregate([("event_type", "count")])
    tab: dict[str, dict[str, int]] = defaultdict(dict)
    for c, t, n in zip(counts["category"].to_pylist(), counts["event_type"].to_pylist(),
                       counts["event_type_count"].to_pylist()):
        tab[c][t] = n
    taxa = {c: tab[c]["purchase"] / tab[c]["add_to_cart"] for c in tab}
    geral = sum(tab[c]["purchase"] for c in tab) / sum(tab[c]["add_to_cart"] for c in tab)
    ordem = sorted(taxa, key=taxa.get)

    fig, ax = plt.subplots(figsize=(9, 4.2))
    vals = [taxa[c] * 100 for c in ordem]
    lo, hi = min(vals), max(vals)
    ax.hlines(ordem, lo - 0.3, vals, color=GRID, linewidth=2)
    ax.plot(vals, ordem, "o", color=BLUE, markersize=10)
    ax.axvline(geral * 100, color=INK_2, linewidth=1, linestyle=(0, (4, 3)))
    ax.set_ylim(-0.5, len(ordem) - 0.2)
    ax.text(geral * 100, len(ordem) - 0.35, f" média geral {geral * 100:.2f}%",
            color=INK_2, fontsize=10, va="center", ha="left")
    for v, c in zip(vals, ordem):
        ax.text(v + 0.05, c, f" {v:.2f}%", va="center", color=INK, fontsize=10)
    ax.set_xlim(lo - 0.3, hi + 0.45)
    ax.xaxis.set_major_formatter(lambda x, _: f"{x:.1f}%")
    _style(ax)
    _titulos(ax, "Compras por item adicionado ao carrinho, por categoria", "purchase ÷ add_to_cart, 5 milhões de eventos · eixo começa em 33%: diferenças de décimos de ponto")
    fig.tight_layout()
    fig.savefig(saida / "funil_conversao.png", dpi=150)
    plt.close(fig)
    return {"taxa_compra_por_carrinho": taxa, "geral": geral, "contagens": tab}


def grafico_sentimento(resultados: Path, dados: Path, saida: Path) -> dict:
    sent = {r["review_id"]: r["sentiment"]
            for r in csv.DictReader((resultados / "sentiment.csv").open(encoding="utf-8"))}
    cruz: dict[int, Counter] = defaultdict(Counter)
    with (dados / "reviews.jsonl").open(encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            cruz[int(r["rating"])][sent[r["review_id"]]] += 1
    ratings = sorted(cruz)
    ordem = [("neg", "negativo", RED), ("neu", "neutro", NEUTRAL), ("pos", "positivo", BLUE)]

    fig, ax = plt.subplots(figsize=(9, 4.4))
    left = [0.0] * len(ratings)
    labels = [f"{r} ★" for r in ratings]
    for key, nome, cor in ordem:
        frac = [cruz[r][key] / sum(cruz[r].values()) * 100 for r in ratings]
        ax.barh(labels, frac, left=left, color=cor, height=0.6, label=nome,
                edgecolor="white", linewidth=2)
        for i, (l, f) in enumerate(zip(left, frac)):
            if f >= 8:
                ax.text(l + f / 2, i, f"{f:.0f}%", ha="center", va="center",
                        color="white" if cor != NEUTRAL else INK, fontsize=10)
        left = [a + b for a, b in zip(left, frac)]
    ax.set_xlim(0, 100)
    ax.xaxis.set_major_formatter(lambda x, _: f"{x:.0f}%")
    _style(ax)
    ax.legend(ncol=3, frameon=False, loc="upper left", bbox_to_anchor=(0, -0.08), fontsize=10)
    _titulos(ax, "Sentimento calculado pelo léxico, por nota da review", "1,25 milhão de reviews; cada barra soma 100% das reviews daquela nota")
    fig.tight_layout()
    fig.savefig(saida / "sentimento_vs_rating.png", dpi=150)
    plt.close(fig)
    return {str(r): dict(cruz[r]) for r in ratings}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--resultados", type=Path, required=True)
    p.add_argument("--dados", type=Path, required=True)
    p.add_argument("--saida", type=Path, default=Path("docs/img"))
    a = p.parse_args()
    a.saida.mkdir(parents=True, exist_ok=True)
    resumo = {
        "receita": grafico_receita(a.resultados, a.saida),
        "funil": grafico_funil(a.dados, a.saida),
        "sentimento_por_rating": grafico_sentimento(a.resultados, a.dados, a.saida),
    }
    print(json.dumps(resumo, ensure_ascii=False, indent=2, sort_keys=True, default=str))


if __name__ == "__main__":
    main()
