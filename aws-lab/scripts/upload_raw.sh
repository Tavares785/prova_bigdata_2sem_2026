#!/usr/bin/env bash
# Envia o dataset em escala, SEM alteração, para s3://<bucket>/raw/ e mostra o volume.
# Cada arquivo vai para uma pasta própria (raw/events_jsonl/events.jsonl, ...):
# o Athena e o Glue tratam uma pasta como uma tabela.
# Uso: aws-lab/scripts/upload_raw.sh [diretorio=aws-lab/data/escala]
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"

SRC="${1:-$LAB_DIR/data/escala}"
date -u +"%Y-%m-%dT%H:%M:%SZ"
for f in "$SRC"/*; do
  name="$(basename "$f")"
  folder="${name//./_}"
  aws s3 cp "$f" "s3://$BUCKET/raw/$folder/$name" --only-show-errors
done
aws s3 ls "s3://$BUCKET/raw/" --recursive --human-readable --summarize
