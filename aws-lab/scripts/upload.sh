#!/usr/bin/env bash
# Envia o dataset para raw/ sem alteração e o script do job para scripts/.
source "$(dirname "$0")/comum.sh"
BUCKET="$(tf_out bucket_name)"
aws s3 sync "$RAIZ/aws-lab/data/escala/" "s3://$BUCKET/raw/" --only-show-errors
aws s3 cp "$RAIZ/aws-lab/job/etl_job.py" "s3://$BUCKET/scripts/etl_job.py"
date -Iseconds
aws s3 ls "s3://$BUCKET/raw/" --recursive --human-readable --summarize