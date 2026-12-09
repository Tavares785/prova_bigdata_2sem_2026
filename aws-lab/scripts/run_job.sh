#!/usr/bin/env bash
# Dispara o Glue Job e acompanha até um estado final. Retorna != 0 se não for SUCCEEDED.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"

RUN_ID="$(aws glue start-job-run --job-name "$JOB" --query JobRunId --output text)"
echo "[job] $(date -u +%H:%M:%S) iniciado: $RUN_ID"
while true; do
  STATE="$(aws glue get-job-run --job-name "$JOB" --run-id "$RUN_ID" --query JobRun.JobRunState --output text)"
  echo "[job] $(date -u +%H:%M:%S) estado: $STATE"
  case "$STATE" in
    SUCCEEDED) break ;;
    FAILED|ERROR|TIMEOUT|STOPPED)
      aws glue get-job-run --job-name "$JOB" --run-id "$RUN_ID" --query JobRun.ErrorMessage --output text
      exit 1 ;;
  esac
  sleep 30
done
aws glue get-job-run --job-name "$JOB" --run-id "$RUN_ID" \
  --query 'JobRun.{estado:JobRunState,inicio:StartedOn,fim:CompletedOn,segundos:ExecutionTime,workers:NumberOfWorkers,tipo:WorkerType,dpu_segundos:DPUSeconds}' \
  --output table
