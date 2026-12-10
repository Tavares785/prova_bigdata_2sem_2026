import argparse
import csv
import json
import subprocess
import sys
import tempfile
from pathlib import Path

SRC = Path(__file__).resolve().parent


def run_stage(stage, input_path, output_path):
    cmd = [sys.executable, str(SRC / f"{stage}.py"),
           "--input", str(input_path), "--output", str(output_path)]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(
            f"Etapa '{stage}' falhou (código {result.returncode}): {result.stderr.strip()}"
        )


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def build_summary(raw_dir, work_dir):
    raw = Path(raw_dir)
    work = Path(work_dir)

    run_stage("stream", raw / "events.jsonl", work / "event_counts.csv")
    event_counts = {r["event_type"]: int(r["count"])
                    for r in read_csv(work / "event_counts.csv")}

    run_stage("nosql", raw / "products.json", work / "products_por_categoria.json")
    with open(work / "products_por_categoria.json", encoding="utf-8") as f:
        products_por_categoria = json.load(f)

    run_stage("rdd", raw / "events.jsonl", work / "revenue_by_user.csv")
    usuarios_com_receita = len(read_csv(work / "revenue_by_user.csv"))

    # AJUSTAR a entrada do sql se o seu sql.py esperar outra coisa
    run_stage("sql", raw, work / "revenue_by_category.csv")
    run_stage("dw", work / "revenue_by_category.csv", work / "top_categories.csv")
    ranked = sorted(read_csv(work / "top_categories.csv"), key=lambda r: int(r["rank"]))
    categorias_ranqueadas = [r["category"] for r in ranked]
    top_category = categorias_ranqueadas[0] if categorias_ranqueadas else None

    run_stage("ml", raw / "features.parquet", work / "ml_metrics.json")
    with open(work / "ml_metrics.json", encoding="utf-8") as f:
        ml_accuracy = float(json.load(f)["accuracy"])

    run_stage("nlp", raw / "reviews.jsonl", work / "sentiment.csv")
    sentiment_counts = {"neg": 0, "neu": 0, "pos": 0}
    for r in read_csv(work / "sentiment.csv"):
        if r["sentiment"] in sentiment_counts:
            sentiment_counts[r["sentiment"]] += 1

    return {
        "event_counts": event_counts,
        "products_por_categoria": products_por_categoria,
        "usuarios_com_receita": usuarios_com_receita,
        "categorias_ranqueadas": categorias_ranqueadas,
        "top_category": top_category,
        "ml_accuracy": ml_accuracy,
        "sentiment_counts": sentiment_counts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    if not Path(args.input).is_dir():
        print("ERRO: --input deve ser um diretório existente", file=sys.stderr)
        sys.exit(1)

    try:
        with tempfile.TemporaryDirectory() as work_dir:
            summary = build_summary(args.input, work_dir)
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, sort_keys=True)
            f.write("\n")
    except Exception as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
