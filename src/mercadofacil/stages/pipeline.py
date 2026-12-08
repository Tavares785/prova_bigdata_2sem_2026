"""Estágio ``pipeline``: encadeia os estágios sobre o diretório bruto e consolida o resumo.

Chama as funções ``executar`` dos estágios no mesmo processo (uma única JVM), com
diretório temporário para os intermediários. Cada estágio lê a saída gravada pelo anterior,
como na correção.
"""
from __future__ import annotations

import csv
import json
import tempfile
from pathlib import Path
from typing import Optional

from ..io_utils import EntradaInexistente, escrever_json

CHAVES = (
    "event_counts", "products_por_categoria", "usuarios_com_receita",
    "categorias_ranqueadas", "top_category", "ml_accuracy", "sentiment_counts",
)
OBRIGATORIOS = (
    "events.jsonl", "products.json", "events.parquet", "products.parquet",
    "features.parquet", "reviews.jsonl",
)


def _csv(caminho: Path):
    return list(csv.DictReader(caminho.read_bytes().decode("utf-8").splitlines()))


def montar_resumo(bruto: Path, trabalho: Path) -> dict:
    from . import dw, ml, nlp, nosql, rdd, sql, stream

    t = trabalho
    stream.executar(bruto / "events.jsonl", t / "event_counts.csv", {})
    nosql.executar(bruto / "products.json", t / "catalog_query.json", {})
    rdd.executar(bruto / "events.jsonl", t / "revenue_by_user.csv", {})
    sql.executar(bruto, t / "revenue_by_category.csv", {})
    dw.executar(t / "revenue_by_category.csv", t / "top_categories.csv", {})
    ml.executar(bruto / "features.parquet", t / "ml_metrics.json", {})
    nlp.executar(bruto / "reviews.jsonl", t / "sentiment.csv", {})

    ranking = _csv(t / "top_categories.csv")
    sentimentos = {"neg": 0, "neu": 0, "pos": 0}
    for linha in _csv(t / "sentiment.csv"):
        sentimentos[linha["sentiment"]] += 1
    return {
        "event_counts": {l["event_type"]: int(l["count"]) for l in _csv(t / "event_counts.csv")},
        "products_por_categoria": json.loads((t / "catalog_query.json").read_text(encoding="utf-8")),
        "usuarios_com_receita": len(_csv(t / "revenue_by_user.csv")),
        "categorias_ranqueadas": [l["category"] for l in sorted(ranking, key=lambda l: int(l["rank"]))],
        "top_category": next((l["category"] for l in ranking if int(l["rank"]) == 1), None),
        "ml_accuracy": json.loads((t / "ml_metrics.json").read_text(encoding="utf-8"))["accuracy"],
        "sentiment_counts": sentimentos,
    }


def executar(entrada: Path, saida: Optional[Path], opcoes: dict) -> None:
    bruto = Path(entrada)
    if not bruto.is_dir():
        raise EntradaInexistente("a entrada do estagio pipeline deve ser um diretorio bruto")
    faltando = [n for n in OBRIGATORIOS if not (bruto / n).is_file() and not (bruto / n).is_dir()]
    if faltando:
        raise EntradaInexistente(f"arquivos ausentes em '{bruto}': {faltando}")
    with tempfile.TemporaryDirectory(prefix="mf-pipeline-") as tmp:
        resumo = montar_resumo(bruto, Path(tmp))
    escrever_json(saida, resumo)