"""Gera docs/img/arquitetura.png (fonte editavel do desenho de arquitetura).

Uso (matplotlib nao faz parte do requirements.txt da prova; veja docs/img/requirements-docs.txt):
    pip install -r docs/img/requirements-docs.txt -c requirements.txt
    python docs/img/gerar_arquitetura.py

Para alterar o desenho, edite as listas CAIXAS e SETAS abaixo e rode de novo.
Sistema de coordenadas: 200 x 110 unidades (x para a direita, y para cima).
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle  # noqa: E402

SAIDA = Path(__file__).resolve().parent / "arquitetura.png"

COR = {
    "origem": "#e8e8e8",
    "local": "#dbeafe",
    "spark": "#bfdbfe",
    "dados": "#fef9c3",
    "aws": "#ffedd5",
    "awsdado": "#fed7aa",
    "api": "#dcfce7",
    "iac": "#fce7f3",
}

# (x, y, largura, altura, texto, cor)
CAIXAS = [
    # Origem
    (2, 78, 20, 12, "gerar_dados.py\nseed 42\n(determinístico)", "origem"),
    (2, 46, 20, 26, "Arquivos de origem\n\nevents.jsonl / .parquet\nproducts.json / .parquet\nreviews.jsonl\ntitles.txt\nfeatures.parquet", "origem"),
    # Local: ingestao e raw
    (29, 86, 26, 12, "Ingestão\n./run.sh <estágio>\n--input / --output", "local"),
    (29, 70, 26, 12, "RAW local\ndata/amostra/\n(somente leitura)", "dados"),
    (29, 38, 26, 16, "Job ETL local\naws-lab/job/etl_job.py\nSilver + quarentena + Gold\n(volume pequeno)", "spark"),
    # Local: processamento
    (60, 92, 26, 8, "wordcount\nMapReduce em Python", "local"),
    (60, 82, 26, 8, "stream\nSpark Structured Streaming", "spark"),
    (60, 72, 26, 8, "nosql\nmotor de documentos próprio", "local"),
    (60, 62, 26, 8, "rdd\nSpark RDD (baixo nível)", "spark"),
    (60, 52, 26, 8, "sql\nSpark SQL / DataFrames", "spark"),
    (60, 42, 26, 8, "ml\nscikit-learn", "local"),
    (60, 32, 26, 8, "nlp\nléxico pos/neg", "local"),
    (60, 18, 26, 10, "pipeline\nexecuta os estágios acima\n→ pipeline_summary.json", "local"),
    # Local: gold e consumo
    (90, 84, 26, 10, "revenue_by_category.csv\n(Gold local)", "dados"),
    (90, 68, 26, 10, "dw: top_categories.csv\n(DW lógico, top 5)", "dados"),
    (90, 52, 26, 10, "viz: dashboard_dataset.csv\n+ gráficos PNG", "dados"),
    (90, 34, 26, 12, "API HTTP local :8000\nThreadingHTTPServer\n/health /receita-por-categoria\n/top-categorias /resumo", "api"),
    # AWS
    (127, 90, 68, 10, "Terraform (provider aws 5.31.0, LabRole por ARN)\nbucket via terraform_data + AWS CLI [A VALIDAR no Lab]", "iac"),
    (127, 70, 20, 12, "S3  raw/\n(cópia fiel)", "awsdado"),
    (151, 68, 22, 16, "Glue Job 4.0\n(glueetl, PySpark)\nvalida e agrega", "aws"),
    (177, 76, 19, 10, "S3  silver/\nParquet tipado", "awsdado"),
    (177, 62, 19, 10, "S3  quarentena/\nrejeitados + motivo", "awsdado"),
    (151, 48, 22, 10, "S3  gold/\nreceita por categoria\n+ outras tabelas", "awsdado"),
    (151, 32, 22, 9, "Glue Crawler", "aws"),
    (177, 32, 19, 9, "Glue Data Catalog", "aws"),
    (177, 16, 19, 10, "Athena\nconsulta à gold", "aws"),
]

# Raias (x, y, largura, altura, titulo, cor da borda)
RAIAS = [
    (26, 4, 93, 102, "LOCAL: container Docker (Python 3.10, JDK 17, Spark local, sem rede)", "#2563eb"),
    (124, 4, 74, 102, "AWS Academy Learner Lab: us-east-1 (LabRole, sem criar IAM)", "#ea580c"),
]

# Setas: lista de pontos (poligonal); a seta fica no ultimo ponto
SETAS = [
    [(12, 78), (12, 72)],
    [(22, 62), (29, 76)],  # arquivos -> RAW local
    [(42, 82), (42, 86)],  # RAW -> ingestao
    [(55, 92), (60, 96)],  # ingestao -> estagios
    [(42, 70), (42, 54)],  # RAW -> job local
    [(86, 56), (90, 86)],  # sql -> gold local
    [(103, 84), (103, 78)],
    [(103, 68), (103, 62)],
    [(103, 52), (103, 46)],
    # upload dos dados originais para a nuvem
    [(12, 46), (12, 7), (125, 7), (125, 76), (127, 76)],
    [(147, 76), (151, 76)],
    [(173, 80), (177, 80)],
    [(173, 70), (177, 68)],
    [(162, 68), (162, 58)],
    [(162, 48), (162, 41)],
    [(173, 36), (177, 36)],
    [(186, 32), (186, 26)],
]


def desenhar() -> None:
    fig, ax = plt.subplots(figsize=(20, 11), dpi=100)
    ax.set_xlim(0, 200)
    ax.set_ylim(0, 110)
    ax.axis("off")

    ax.text(100, 107.5, "MercadoFacil: arquitetura da plataforma de dados "
            "(Origem → Ingestão → Raw/Silver/Gold → Processamento distribuído → DW → Visualização/API)",
            ha="center", va="center", fontsize=13, fontweight="bold")

    for x, y, w, h, titulo, cor in RAIAS:
        ax.add_patch(Rectangle((x, y), w, h, fill=False, edgecolor=cor, linewidth=2.2, linestyle="--"))
        ax.text(x + 1, y + h - 1.5, titulo, ha="left", va="top", fontsize=10, color=cor, fontweight="bold")

    for x, y, w, h, texto, cor in CAIXAS:
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.2,rounding_size=0.8",
                                    facecolor=COR[cor], edgecolor="#374151", linewidth=1.1))
        ax.text(x + w / 2, y + h / 2, texto, ha="center", va="center", fontsize=8.2)

    for pts in SETAS:
        for ini, fim in zip(pts[:-2], pts[1:-1]):
            ax.plot([ini[0], fim[0]], [ini[1], fim[1]], color="#374151", linewidth=1.3)
        a, b = pts[-2], pts[-1]
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=14,
                                     color="#374151", linewidth=1.3, shrinkA=0, shrinkB=0))

    ax.text(70, 8.5, "aws s3 sync (dados originais, sem alteração) →", fontsize=8, color="#374151",
            ha="left", va="bottom", style="italic")
    ax.text(100, 1.2,
            "Camadas: Raw = dados originais; Silver = Parquet tipado e validado (+ quarentena); "
            "Gold = tabelas de negócio. Localmente a Gold são os CSVs/JSON dos estágios; "
            "na nuvem, S3 gold/ + Glue Catalog + Athena.",
            ha="center", va="bottom", fontsize=8.5)
    fig.savefig(SAIDA, bbox_inches="tight", facecolor="white")
    print(f"gravado: {SAIDA}")


if __name__ == "__main__":
    desenhar()
