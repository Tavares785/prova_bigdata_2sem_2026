#!/bin/sh
set -eu

if [ "$#" -ne 1 ]; then
    echo "Uso: $0 <nome-do-bucket>" >&2
    exit 2
fi

BUCKET_NAME=$1
ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
DATA_DIR="${ROOT_DIR}/aws-lab/data/escala"

docker run --rm --user "$(id -u):$(id -g)" \
    -v "${ROOT_DIR}:/workspace" \
    --entrypoint python mercadofacil-bigdata:latest \
    /workspace/gerar_dados.py \
    --modo escala --seed 42 \
    --formatos titles.txt events.jsonl events.parquet products.json products.parquet reviews.jsonl \
    --saida "/workspace/aws-lab/data/escala"
docker run --rm --user "$(id -u):$(id -g)" \
    -v "${ROOT_DIR}:/workspace" \
    --entrypoint python mercadofacil-bigdata:latest \
    /workspace/scripts/gerar_features_por_lotes.py \
    --eventos /workspace/aws-lab/data/escala/events.parquet \
    --produtos /workspace/aws-lab/data/escala/products.parquet \
    --saida /workspace/aws-lab/data/escala/features.parquet.gerado
mv -f "${DATA_DIR}/features.parquet.gerado" "${DATA_DIR}/features.parquet"
aws s3 cp "${DATA_DIR}/" "s3://${BUCKET_NAME}/raw/" \
    --recursive --region us-east-1
aws s3 ls "s3://${BUCKET_NAME}/raw/" \
    --recursive --summarize --region us-east-1
