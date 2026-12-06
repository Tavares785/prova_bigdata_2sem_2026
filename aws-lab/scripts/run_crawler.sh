#!/usr/bin/env bash
# Roda o crawler da gold e espera terminar; lista as tabelas criadas.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"

aws glue start-crawler --name "$CRAWLER"
while [ "$(aws glue get-crawler --name "$CRAWLER" --query Crawler.State --output text)" != "READY" ]; do
  echo "[crawler] $(date -u +%H:%M:%S) rodando..."
  sleep 20
done
aws glue get-crawler --name "$CRAWLER" --query 'Crawler.LastCrawl.{status:Status,erro:ErrorMessage}' --output table
aws glue get-tables --database-name "$DATABASE" --query 'TableList[].Name' --output table
