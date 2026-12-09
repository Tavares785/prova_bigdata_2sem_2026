"""Estágio pipeline — executa os estágios anteriores e consolida um resumo.

Os estágios rodam de verdade (mesmas funções ``run`` usadas pelo ``run.sh``),
gravando suas saídas num diretório temporário; o resumo é montado lendo esses
arquivos, exatamente como um consumidor externo faria. Assim o pipeline valida o
encadeamento sql -> dw -> viz e não duplica regra de negócio.
"""
from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

from mercadofacil.io_utils import read_csv, write_json
from mercadofacil.stages import dw, ml, nlp, nosql, rdd, sql, stream, viz, wordcount


def run_all(raw_dir: Path, work: Path) -> dict[str, Path]:
    """Executa todos os estágios de arquivo e devolve o caminho de cada saída."""
    out = {
        "wordcount": work / "wordcount.csv",
        "stream": work / "event_counts.csv",
        "nosql": work / "catalog_query.json",
        "rdd": work / "revenue_by_user.csv",
        "sql": work / "revenue_by_category.csv",
        "ml": work / "ml_metrics.json",
        "nlp": work / "sentiment.csv",
        "dw": work / "top_categories.csv",
        "viz": work / "dashboard_dataset.csv",
    }
    wordcount.run(raw_dir / "titles.txt", out["wordcount"])
    stream.run(raw_dir / "events.jsonl", out["stream"])
    nosql.run(raw_dir / "products.json", out["nosql"])
    rdd.run(raw_dir / "events.jsonl", out["rdd"])
    sql.run(raw_dir, out["sql"])
    dw.run(out["sql"], out["dw"])
    viz.run(out["dw"], out["viz"])
    ml.run(raw_dir / "features.parquet", out["ml"])
    nlp.run(raw_dir / "reviews.jsonl", out["nlp"])
    return out


def build_summary(out: dict[str, Path]) -> dict:
    event_counts = {r["event_type"]: int(r["count"]) for r in read_csv(out["stream"])}
    products = json.loads(out["nosql"].read_text(encoding="utf-8"))
    users = read_csv(out["rdd"])
    ranked = sorted(read_csv(out["dw"]), key=lambda r: int(r["rank"]))
    categories = [r["category"] for r in ranked]
    accuracy = json.loads(out["ml"].read_text(encoding="utf-8"))["accuracy"]

    sentiment_counts = {"neg": 0, "neu": 0, "pos": 0}
    for r in read_csv(out["nlp"]):
        sentiment_counts[r["sentiment"]] += 1

    return {
        "event_counts": event_counts,
        "products_por_categoria": products,
        "usuarios_com_receita": len(users),
        "categorias_ranqueadas": categories,
        "top_category": categories[0] if categories else None,
        "ml_accuracy": accuracy,
        "sentiment_counts": sentiment_counts,
    }


def run(input_path: Path, output_path: Path) -> None:
    if not input_path.is_dir():
        raise NotADirectoryError(f"o pipeline espera o diretório bruto: {input_path}")
    work = Path(tempfile.mkdtemp(prefix="mf_pipeline_"))
    try:
        summary = build_summary(run_all(input_path, work))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    write_json(output_path, summary)
