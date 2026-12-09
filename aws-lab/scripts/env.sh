#!/usr/bin/env bash
# Variáveis comuns aos scripts da AWS, lidas dos outputs do Terraform.
# Uso: source aws-lab/scripts/env.sh
set -euo pipefail

LAB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TF="${TF:-terraform}"
export AWS_DEFAULT_REGION="${AWS_DEFAULT_REGION:-us-east-1}"

tf_out() { "$TF" -chdir="$LAB_DIR/infra" output -raw "$1"; }

BUCKET="$(tf_out bucket_name)"
JOB="$(tf_out glue_job_name)"
CRAWLER="$(tf_out glue_crawler_name)"
DATABASE="$(tf_out glue_database)"
WORKGROUP="$(tf_out athena_workgroup)"
export LAB_DIR BUCKET JOB CRAWLER DATABASE WORKGROUP
echo "[env] bucket=$BUCKET job=$JOB crawler=$CRAWLER db=$DATABASE wg=$WORKGROUP"
