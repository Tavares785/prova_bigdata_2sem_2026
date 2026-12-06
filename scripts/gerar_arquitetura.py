"""Gera docs/img/arquitetura.png e docs/img/arquitetura.excalidraw do mesmo layout.

O .excalidraw abre em https://excalidraw.com (File > Open) para edição.
Uso: python scripts/gerar_arquitetura.py [saida=docs/img]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

INK, INK_2 = "#191919", "#666666"
LOCAL_BG, CLOUD_BG = "#eef5fd", "#fff3ea"
LOCAL_EDGE, CLOUD_EDGE = "#257de0", "#f47230"
BOX_BG = "#ffffff"

# (id, x, y, w, h, texto, cor_borda)  — coordenadas em "pixels" do Excalidraw
LANES = [
    ("lane_local", 20, 70, 1560, 330, "LOCAL — container Docker (Python 3.10 + JDK 17, sem rede)", LOCAL_EDGE, LOCAL_BG),
    ("lane_cloud", 20, 430, 1560, 390, "NUVEM — AWS Learner Lab, us-east-1 (LabRole)", CLOUD_EDGE, CLOUD_BG),
]
COLS = [("ORIGEM", 40), ("INGESTÃO / ARMAZENAMENTO", 300), ("PROCESSAMENTO", 600),
        ("SERVIÇO / CATÁLOGO", 980), ("CONSUMO", 1300)]
BOXES = [
    # local
    ("gen_a", 40, 160, 220, 80, "gerar_dados.py\n--modo amostra (seed 42)", LOCAL_EDGE),
    ("amostra", 300, 150, 240, 100, "data/amostra/\nJSONL · JSON · Parquet · TXT\n(60 eventos)", LOCAL_EDGE),
    ("stages", 600, 110, 330, 180,
     "./run.sh <estágio>\nwordcount: MapReduce\nstream: Spark Structured Streaming\nnosql: coleção de documentos\n"
     "rdd: Spark RDD · sql: Spark SQL\nml: scikit-learn · nlp: léxico\ndw · viz · pipeline", LOCAL_EDGE),
    ("saidas", 980, 120, 270, 90, "saídas CSV / JSON\nrevenue_by_category · top_categories\ndashboard_dataset · pipeline_summary", LOCAL_EDGE),
    ("api", 980, 250, 270, 90, "API HTTP :8000\nThreadingHTTPServer (somente leitura)", LOCAL_EDGE),
    ("cliente", 1300, 250, 250, 90, "Clientes\ncurl · dashboard · apps", LOCAL_EDGE),
    ("graficos", 1300, 120, 250, 90, "docs/img/*.png\n(gráficos do relatório)", LOCAL_EDGE),
    # nuvem
    ("gen_e", 40, 520, 220, 80, "gerar_dados.py\n--modo escala\n(5 milhões de eventos)", CLOUD_EDGE),
    ("raw", 300, 510, 240, 100, "S3 raw/\narquivos sem alteração\n(1 pasta por arquivo)", CLOUD_EDGE),
    ("glue", 600, 500, 330, 120, "AWS Glue Job (glueetl 4.0)\nPySpark · G.1X × 4 workers\nvalida → silver · agrega → gold", CLOUD_EDGE),
    ("silver", 600, 670, 330, 90, "S3 silver/ (Parquet tipado,\nparticionado por event_type)\nS3 quarentena/ (motivo)", CLOUD_EDGE),
    ("gold", 980, 500, 270, 90, "S3 gold/ (Parquet)\nreceita_por_categoria\nfunil_por_categoria · receita_mensal", CLOUD_EDGE),
    ("crawler", 980, 640, 270, 90, "Glue Crawler →\nGlue Data Catalog\n(banco mercadofacil_gold)", CLOUD_EDGE),
    ("athena", 1300, 570, 250, 100, "Amazon Athena\nSQL sob demanda\n(workgroup mercadofacil-wg)", CLOUD_EDGE),
    ("tf", 40, 700, 500, 90, "Terraform (provider aws 5.31.0)\nCloudFormation → bucket · Glue job/crawler/DB · Athena WG\ncria e destrói tudo a cada sessão do Lab", INK_2),
]
ARROWS = [
    ("gen_a", "amostra"), ("amostra", "stages"), ("stages", "saidas"), ("saidas", "api"),
    ("api", "cliente"), ("saidas", "graficos"),
    ("gen_e", "raw"), ("raw", "glue"), ("glue", "silver"), ("silver", "glue"), ("glue", "gold"),
    ("gold", "crawler"), ("crawler", "athena"), ("gold", "athena"),
]
# A mesma lógica de silver/gold roda localmente (job em --master local[2]).
DASHED = [("stages", "glue", "mesmo job roda local\n(aws-lab/scripts/run_local.sh)")]

# Desloca faixas e caixas para baixo, abrindo uma linha só para os títulos das colunas.
DY = 40
LANES = [(i, x, y + DY, w, h, t, e, b) for i, x, y, w, h, t, e, b in LANES]
BOXES = [(i, x, y + DY, w, h, t, e) for i, x, y, w, h, t, e in BOXES]
COL_Y = 92
H = 870


def _box(i):
    return next(b for b in BOXES if b[0] == i)


def _anchor(src, dst):
    _, x1, y1, w1, h1, *_ = _box(src)
    _, x2, y2, w2, h2, *_ = _box(dst)
    c1 = (x1 + w1 / 2, y1 + h1 / 2)
    c2 = (x2 + w2 / 2, y2 + h2 / 2)
    if abs(c1[0] - c2[0]) > abs(c1[1] - c2[1]):  # horizontal
        a = (x1 + w1, c1[1]) if c2[0] > c1[0] else (x1, c1[1])
        b = (x2, c2[1]) if c2[0] > c1[0] else (x2 + w2, c2[1])
    else:
        a = (c1[0], y1 + h1) if c2[1] > c1[1] else (c1[0], y1)
        b = (c2[0], y2) if c2[1] > c1[1] else (c2[0], y2 + h2)
    if (src, dst) == ("silver", "glue"):
        a, b = (a[0] + 60, a[1]), (b[0] + 60, b[1])
    if (src, dst) == ("glue", "silver"):
        a, b = (a[0] - 60, a[1]), (b[0] - 60, b[1])
    return a, b


# ----------------------------------------------------------------- PNG
def render_png(path: Path) -> None:
    fig, ax = plt.subplots(figsize=(16, 8.6))
    ax.set_xlim(0, 1600)
    ax.set_ylim(H, 0)
    ax.axis("off")
    ax.text(20, 30, "Arquitetura da plataforma de dados da MercadoFacil", fontsize=17,
            weight="bold", color=INK, va="center")
    ax.text(20, 55, "Origem → ingestão → processamento → serviço → consumo, e onde cada componente roda",
            fontsize=11, color=INK_2, va="center")
    for _, x, y, w, h, label, edge, bg in LANES:
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=12",
                                    fc=bg, ec=edge, lw=1.5))
        ax.text(x + 14, y + 20, label, fontsize=11, weight="bold", color=edge, va="center")
    for name, x in COLS:
        ax.text(x, COL_Y, name, fontsize=9.5, color=INK_2, weight="bold", va="center")
    for _, x, y, w, h, label, edge in BOXES:
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=8",
                                    fc=BOX_BG, ec=edge, lw=1.6))
        lines = label.split("\n")
        ax.text(x + w / 2, y + h / 2, lines[0] + ("\n" + "\n".join(lines[1:]) if len(lines) > 1 else ""),
                ha="center", va="center", fontsize=9.2, color=INK, linespacing=1.35)
    for s, d in ARROWS:
        a, b = _anchor(s, d)
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=14, color=INK_2, lw=1.4))
    for s, d, label in DASHED:
        a, b = _anchor(s, d)
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=14, color=INK_2,
                                     lw=1.2, linestyle=(0, (5, 4))))
        ax.text((a[0] + b[0]) / 2 + 10, (a[1] + b[1]) / 2 + 30, label, fontsize=8.5, color=INK_2)
    fig.tight_layout()
    fig.savefig(path, dpi=130, facecolor="white")
    plt.close(fig)


# ----------------------------------------------------------- Excalidraw
def _base(eid, etype, x, y, w, h, stroke, bg="transparent", **kw):
    seed = abs(hash(eid)) % 2_000_000_000
    el = {
        "id": eid, "type": etype, "x": x, "y": y, "width": w, "height": h, "angle": 0,
        "strokeColor": stroke, "backgroundColor": bg, "fillStyle": "solid", "strokeWidth": 2,
        "strokeStyle": "solid", "roughness": 1, "opacity": 100, "groupIds": [], "frameId": None,
        "roundness": {"type": 3}, "seed": seed, "version": 1, "versionNonce": seed,
        "isDeleted": False, "boundElements": [], "updated": 1, "link": None, "locked": False,
    }
    el.update(kw)
    return el


def _text(eid, x, y, w, h, text, size=16, color=INK, container=None, align="center"):
    return _base(eid, "text", x, y, w, h, color, roundness=None, text=text, originalText=text,
                 fontSize=size, fontFamily=2, textAlign=align,
                 verticalAlign="middle" if container else "top", containerId=container,
                 lineHeight=1.25, autoResize=True)


def render_excalidraw(path: Path) -> None:
    els = [
        _text("titulo", 20, 15, 900, 30, "Arquitetura da plataforma de dados da MercadoFacil", 24, align="left"),
    ]
    for lid, x, y, w, h, label, edge, bg in LANES:
        els.append(_base(lid, "rectangle", x, y, w, h, edge, bg, strokeWidth=1))
        els.append(_text(lid + "_t", x + 14, y + 8, w - 30, 24, label, 18, edge, align="left"))
    for i, (name, x) in enumerate(COLS):
        els.append(_text(f"col{i}", x, COL_Y - 9, 260, 18, name, 13, INK_2, align="left"))
    for bid, x, y, w, h, label, edge in BOXES:
        rect = _base(bid, "rectangle", x, y, w, h, edge, BOX_BG,
                     boundElements=[{"type": "text", "id": bid + "_t"}])
        els.append(rect)
        n = label.count("\n") + 1
        th = n * 16 * 1.25
        els.append(_text(bid + "_t", x + 5, y + (h - th) / 2, w - 10, th, label, 14, INK, container=bid))
    arrows = [(s, d, "solid") for s, d in ARROWS] + [(s, d, "dashed") for s, d, _ in DASHED]
    for k, (s, d, style) in enumerate(arrows):
        a, b = _anchor(s, d)
        aid = f"seta{k}"
        els.append(_base(aid, "arrow", a[0], a[1], b[0] - a[0], b[1] - a[1], INK_2,
                         strokeStyle=style, roundness={"type": 2},
                         points=[[0, 0], [b[0] - a[0], b[1] - a[1]]],
                         startBinding={"elementId": s, "focus": 0, "gap": 4},
                         endBinding={"elementId": d, "focus": 0, "gap": 4},
                         startArrowhead=None, endArrowhead="arrow"))
        for el in els:
            if el["id"] in (s, d):
                el["boundElements"].append({"type": "arrow", "id": aid})
    for s, d, label in DASHED:
        a, b = _anchor(s, d)
        els.append(_text("rotulo_tracejada", (a[0] + b[0]) / 2 + 10, (a[1] + b[1]) / 2 + 20,
                         300, 40, label, 13, INK_2, align="left"))
    doc = {"type": "excalidraw", "version": 2, "source": "https://excalidraw.com",
           "elements": els, "appState": {"viewBackgroundColor": "#ffffff", "gridSize": None},
           "files": {}}
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "docs/img")
    out.mkdir(parents=True, exist_ok=True)
    render_png(out / "arquitetura.png")
    render_excalidraw(out / "arquitetura.excalidraw")
    print(f"gerados: {out / 'arquitetura.png'} e {out / 'arquitetura.excalidraw'}")
