#!/usr/bin/env bash
# Executa uma consulta no Athena e mostra resultado, bytes escaneados e tempo.
# Uso: aws-lab/scripts/athena.sh "SELECT ..."      (ou)    aws-lab/scripts/athena.sh -f arquivo.sql
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"

if [ "${1:-}" = "-f" ]; then SQL="$(cat "$2")"; else SQL="$1"; fi
SQL="${SQL//\$\{BUCKET\}/$BUCKET}"   # substitui o placeholder ${BUCKET}
echo "[athena] consulta:"; echo "$SQL" | sed "s/^/    /"

QID="$(aws athena start-query-execution --work-group "$WORKGROUP" \
  --query-execution-context Database="$DATABASE" \
  --query-string "$SQL" --query QueryExecutionId --output text)"
while true; do
  STATE="$(aws athena get-query-execution --query-execution-id "$QID" --query QueryExecution.Status.State --output text)"
  case "$STATE" in SUCCEEDED|FAILED|CANCELLED) break ;; esac
  sleep 2
done
echo "[athena] $(date -u +%Y-%m-%dT%H:%M:%SZ) estado=$STATE id=$QID"
aws athena get-query-execution --query-execution-id "$QID" \
  --query 'QueryExecution.{bytes_escaneados:Statistics.DataScannedInBytes,tempo_ms:Statistics.EngineExecutionTimeInMillis,erro:Status.StateChangeReason}' \
  --output table
[ "$STATE" = "SUCCEEDED" ] && aws athena get-query-results --query-execution-id "$QID" --output text \
  --query 'ResultSet.Rows[].Data[].VarCharValue' | head -40
