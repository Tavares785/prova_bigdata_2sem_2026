#!/usr/bin/env bash
# Executa a cadeia completa de estágios sobre um diretório de dados.
# Uso: scripts/run_all.sh [entrada=data/amostra] [saida=out]
# Dentro do container (sem rede):
#   docker run --rm --network none -v "$PWD/out:/app/out" mercadofacil scripts/run_all.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
IN="${1:-$ROOT/data/amostra}"
OUT="${2:-$ROOT/out}"
mkdir -p "$OUT"
R="$ROOT/run.sh"

step() { local t0=$SECONDS; "$R" "$@"; echo "ok  $1 ($((SECONDS - t0)) s)"; }

step wordcount --input "$IN/titles.txt"        --output "$OUT/wordcount.csv"
step stream    --input "$IN/events.jsonl"      --output "$OUT/event_counts.csv"
step nosql     --input "$IN/products.json"     --output "$OUT/catalog_query.json"
step rdd       --input "$IN/events.jsonl"      --output "$OUT/revenue_by_user.csv"
step sql       --input "$IN"                   --output "$OUT/revenue_by_category.csv"
step ml        --input "$IN/features.parquet"  --output "$OUT/ml_metrics.json"
step nlp       --input "$IN/reviews.jsonl"     --output "$OUT/sentiment.csv"
step dw        --input "$OUT/revenue_by_category.csv" --output "$OUT/top_categories.csv"
step viz       --input "$OUT/top_categories.csv"      --output "$OUT/dashboard_dataset.csv"
step pipeline  --input "$IN"                   --output "$OUT/pipeline_summary.json"
echo "saídas em $OUT"
