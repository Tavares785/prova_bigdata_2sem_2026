#!/usr/bin/env bash
# Inicia o job Glue e espera o estado final (SUCCEEDED, FAILED, TIMEOUT ou STOPPED).
source "$(dirname "$0")/comum.sh"
JOB="$(tf_out glue_job_name)"
RUN_ID="$(aws glue start-job-run --job-name "$JOB" --query JobRunId --output text)"
echo "job=$JOB run=$RUN_ID inicio=$(date -Iseconds)"
while true; do
  ESTADO="$(aws glue get-job-run --job-name "$JOB" --run-id "$RUN_ID" --query JobRun.JobRunState --output text)"
  echo "$(date -Iseconds) $ESTADO"
  case "$ESTADO" in SUCCEEDED|FAILED|TIMEOUT|STOPPED|ERROR) break ;; esac
  sleep 30
done
aws glue get-job-run --job-name "$JOB" --run-id "$RUN_ID" \
  --query 'JobRun.{estado:JobRunState,segundos:ExecutionTime,workers:NumberOfWorkers,tipo:WorkerType,versao:GlueVersion,erro:ErrorMessage}'
[ "$ESTADO" = "SUCCEEDED" ]