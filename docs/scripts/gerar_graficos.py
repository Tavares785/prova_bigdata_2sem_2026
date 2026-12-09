"""Gera os gráficos PNG de docs/visualizacao.md e docs/analise.md.

Lê somente as saídas reais: docs/dados/<amostra|escala>/dashboard_dataset.csv
(estágio viz) e docs/dados/numeros.json (calcular_numeros.py, que inclui a
gold do job ETL local e as métricas do modelo).

Uso (na raiz do repositório):
    python docs/scripts/gerar_graficos.py
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
DADOS = RAIZ / "docs" / "dados"
IMG = RAIZ / "docs" / "img"

# Paleta de referência (validada para daltonismo): série 1 azul, série 2 laranja;
# texto sempre em tinta neutra, nunca na cor da série.
AZUL = "#257de0"
LARANJA = "#f47230"
TEXTO = "#191919"
TEXTO_2 = "#666666"
GRADE = "#e5e5e5"
SEQUENCIAL = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]


def _estilo() -> None:
    plt.rcParams.update({
        "font.size": 10,
        "axes.edgecolor": GRADE,
        "axes.labelcolor": TEXTO_2,
        "axes.titlecolor": TEXTO,
        "axes.titlesize": 12,
        "axes.titleweight": "bold",
        "axes.titlelocation": "left",
        "xtick.color": TEXTO_2,
        "ytick.color": TEXTO,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "figure.dpi": 150,
        "savefig.bbox": "tight",
    })


def _br(valor: float, casas: int = 0) -> str:
    """Número no formato brasileiro (1.234,56)."""
    texto = f"{valor:,.{casas}f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def receita_por_categoria() -> Path:
    """Barras horizontais: receita e participação por categoria (amostra e escala)."""
    fig, eixos = plt.subplots(1, 2, figsize=(11, 3.6), gridspec_kw={"width_ratios": [3, 5]})
    for eixo, (base, titulo) in zip(eixos, [("amostra", "Amostra (60 eventos)"),
                                            ("escala", "Escala (5 milhões de eventos)")]):
        df = pd.read_csv(DADOS / base / "dashboard_dataset.csv").sort_values("rank", ascending=False)
        unidade, divisor = ("R$", 1) if base == "amostra" else ("R$ mi", 1e6)
        valores = df["revenue"] / divisor
        eixo.barh(df["category"], valores, color=AZUL, height=0.6)
        for y, (v, pct) in enumerate(zip(valores, df["pct_share"])):
            eixo.text(v, y, f"  {_br(v, 2)} ({_br(pct, 2)}%)", va="center", color=TEXTO, fontsize=9)
        eixo.set_xlim(0, valores.max() * 1.45)
        eixo.set_xlabel(f"receita ({unidade})")
        eixo.set_title(titulo, fontsize=10, color=TEXTO_2, fontweight="normal")
        eixo.grid(axis="x", color=GRADE, linewidth=0.8)
        eixo.set_axisbelow(True)
    fig.suptitle("Receita por categoria (estágio viz: dashboard_dataset.csv)", x=0.01, ha="left",
                 fontweight="bold", color=TEXTO)
    destino = IMG / "receita_por_categoria.png"
    fig.savefig(destino)
    plt.close(fig)
    return destino


def funil(numeros: dict) -> Path:
    """Funil view -> carrinho -> compra em escala, total e por categoria."""
    contagem = numeros["escala"]["eventos"]["event_counts"]
    etapas = [("view", "visualização"), ("add_to_cart", "carrinho"), ("purchase", "compra")]
    totais = [contagem[e] for e, _ in etapas]
    gold = pd.DataFrame(numeros["escala"]["etl_local"]["funil_por_categoria"])
    for col in ("views", "add_to_cart", "purchases"):
        gold[col] = gold[col].astype(int)
    gold["taxa_conversao_pct"] = gold["taxa_conversao_pct"].astype(float)

    fig, (esq, dir_) = plt.subplots(1, 2, figsize=(11, 3.6), gridspec_kw={"width_ratios": [1, 1]})
    y = range(len(etapas))[::-1]
    esq.barh(list(y), [t / 1e6 for t in totais], color=AZUL, height=0.6)
    for yi, t in zip(y, totais):
        esq.text(t / 1e6, yi, f"  {_br(t)} ({_br(t / totais[0] * 100, 1)}% das views)",
                 va="center", color=TEXTO, fontsize=9)
    esq.set_yticks(list(y), [n for _, n in etapas])
    esq.set_xlim(0, totais[0] / 1e6 * 2.0)
    esq.set_xlabel("eventos (milhões)")
    esq.set_title("Total de eventos por etapa", fontsize=10, color=TEXTO_2, fontweight="normal")
    esq.grid(axis="x", color=GRADE, linewidth=0.8)
    esq.set_axisbelow(True)

    g = gold.sort_values("taxa_conversao_pct")
    dir_.barh(g["category"], g["taxa_conversao_pct"], color=AZUL, height=0.6)
    for yi, v in enumerate(g["taxa_conversao_pct"]):
        dir_.text(v, yi, f"  {_br(v, 2)}%", va="center", color=TEXTO, fontsize=9)
    dir_.set_xlim(0, 20)
    dir_.set_xlabel("compras / views (%)")
    dir_.set_title("Taxa de conversão por categoria (gold funil_por_categoria)",
                   fontsize=10, color=TEXTO_2, fontweight="normal")
    dir_.grid(axis="x", color=GRADE, linewidth=0.8)
    dir_.set_axisbelow(True)
    fig.suptitle("Funil de eventos em escala (5 milhões de eventos)", x=0.01, ha="left",
                 fontweight="bold", color=TEXTO)
    destino = IMG / "funil_eventos.png"
    fig.savefig(destino)
    plt.close(fig)
    return destino


def sentimento_rating(numeros: dict) -> Path:
    """Mapa de calor: sentimento calculado (léxico) x rating, em escala."""
    cruz = numeros["escala"]["sentimento"]["crosstab"]
    linhas = ["pos", "neu", "neg"]
    colunas = sorted({int(r) for s in cruz.values() for r in s})
    matriz = [[cruz.get(s, {}).get(str(r), 0) for r in colunas] for s in linhas]
    total = sum(sum(l) for l in matriz)
    from matplotlib.colors import LinearSegmentedColormap

    cmap = LinearSegmentedColormap.from_list("azul", ["#f5f9fe"] + SEQUENCIAL)
    fig, eixo = plt.subplots(figsize=(7, 3.4))
    imagem = eixo.imshow(matriz, cmap=cmap, aspect="auto", vmin=0)
    for i, linha in enumerate(matriz):
        for j, v in enumerate(linha):
            cor = "white" if v > max(max(l) for l in matriz) * 0.55 else TEXTO
            rotulo = f"{_br(v)}\n({_br(v / total * 100, 1)}%)" if v else "0"
            eixo.text(j, i, rotulo, ha="center", va="center", color=cor, fontsize=8.5)
    eixo.set_xticks(range(len(colunas)), [str(c) for c in colunas])
    eixo.set_yticks(range(len(linhas)), linhas)
    eixo.set_xlabel("rating informado pelo cliente")
    eixo.set_ylabel("sentimento calculado")
    eixo.spines[:].set_visible(False)
    eixo.tick_params(length=0)
    fig.colorbar(imagem, ax=eixo, label="reviews", shrink=0.8)
    eixo.set_title(f"Sentimento (léxico) x rating, {_br(total)} reviews em escala")
    destino = IMG / "sentimento_x_rating.png"
    fig.savefig(destino)
    plt.close(fig)
    return destino


def modelo_vs_baseline(numeros: dict) -> Path:
    """Barras agrupadas: árvore x classe majoritária, amostra e escala."""
    metricas = [("accuracy", "acurácia"), ("precision", "precisão\n(compra)"),
                ("recall", "recall\n(compra)"), ("f1", "F1\n(compra)")]
    fig, eixos = plt.subplots(1, 2, figsize=(11, 3.6), sharey=True)
    for eixo, base in zip(eixos, ["amostra", "escala"]):
        ml = numeros[base]["ml"]

        def valor(modelo: str, m: str) -> float:
            return ml[modelo]["accuracy"] if m == "accuracy" else ml[modelo]["classe_1"][m]

        x = range(len(metricas))
        largura = 0.38
        for desloc, modelo, cor, nome in [(-largura / 2 - 0.01, "arvore", AZUL, "árvore de decisão"),
                                          (largura / 2 + 0.01, "baseline", LARANJA, "sempre 'não compra'")]:
            valores = [valor(modelo, m) for m, _ in metricas]
            eixo.bar([i + desloc for i in x], valores, width=largura, color=cor, label=nome)
            for i, v in zip(x, valores):
                eixo.text(i + desloc, v + 0.02, _br(v, 2), ha="center", color=TEXTO, fontsize=8)
        eixo.set_xticks(list(x), [n for _, n in metricas])
        eixo.set_ylim(0, 1.12)
        eixo.grid(axis="y", color=GRADE, linewidth=0.8)
        eixo.set_axisbelow(True)
        eixo.set_title(f"{base.capitalize()}: {_br(ml['teste'])} linhas de teste",
                       fontsize=10, color=TEXTO_2, fontweight="normal")
    eixos[0].legend(frameon=False, loc="upper right", fontsize=8.5)
    fig.suptitle("Estágio ml: árvore de decisão x linha de base (classe majoritária)",
                 x=0.01, ha="left", fontweight="bold", color=TEXTO)
    destino = IMG / "ml_modelo_vs_baseline.png"
    fig.savefig(destino)
    plt.close(fig)
    return destino


def main() -> None:
    _estilo()
    IMG.mkdir(parents=True, exist_ok=True)
    numeros = json.loads((DADOS / "numeros.json").read_text(encoding="utf-8"))
    for caminho in (receita_por_categoria(), funil(numeros), sentimento_rating(numeros),
                    modelo_vs_baseline(numeros)):
        print(f"gravado {caminho.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
