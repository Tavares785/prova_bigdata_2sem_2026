#!/usr/bin/env bash
# Roda o crawler da gold e espera terminar.
source "$(dirname "$0")/comum.sh"
CRAWLER="$(tf_out glue_crawler_name)"
aws glue start-crawler --name "$CRAWLER"
sleep 20
while [ "$(aws glue get-crawler --name "$CRAWLER" --query Crawler.State --output text)" != "READY" ]; do sleep 15; done
aws glue get-crawler --name "$CRAWLER" --query 'Crawler.LastCrawl'
aws glue get-tables --database-name "$(tf_out glue_database)" --query 'TableList[].Name'