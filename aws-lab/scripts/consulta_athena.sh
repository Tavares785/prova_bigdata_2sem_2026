#!/usr/bin/env bash
# Executa uma consulta no Athena e imprime resultado, tempo e volume escaneado.
# Uso: aws-lab/scripts/consulta_athena.sh "SELECT category, revenue FROM receita_por_categoria ORDER BY category"
source "$(dirname "$0")/comum.sh"
SQL="${1:-SELECT category, revenue FROM receita_por_categoria ORDER BY category}"
BUCKET="$(tf_out bucket_name)"
QID="$(aws athena start-query-execution --query-string "$SQL" \
  --query-execution-context Database="$(tf_out glue_database)" \
  --result-configuration OutputLocation="s3://$BUCKET/athena-resultados/" \
  --query QueryExecutionId --output text)"
while true; do
  E="$(aws athena get-query-execution --query-execution-id "$QID" --query QueryExecution.Status.State --output text)"
  case "$E" in SUCCEEDED|FAILED|CANCELLED) break ;; esac; sleep 2
done
aws athena get-query-execution --query-execution-id "$QID" \
  --query 'QueryExecution.{estado:Status.State,ms:Statistics.TotalExecutionTimeInMillis,bytes:Statistics.DataScannedInBytes}'
aws athena get-query-results --query-execution-id "$QID" --output table