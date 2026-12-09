#!/usr/bin/env bash
# Dispara o Glue Job, acompanha até terminar e mostra estado e tempo (evidência 4).
# Uso: bash aws-lab/scripts/rodar_job.sh
source "$(dirname "${BASH_SOURCE[0]}")/_comum.sh"

exigir_credenciais
JOB="$(tf_out glue_job)"

RUN_ID="$(aws glue start-job-run --job-name "${JOB}" --query JobRunId --output text)"
mkdir -p "${LAB}/data"
echo "${RUN_ID}" > "${LAB}/data/ultimo_job_run.txt"
echo "[$(agora)] job ${JOB} iniciado: ${RUN_ID}"

while true; do
  ESTADO="$(aws glue get-job-run --job-name "${JOB}" --run-id "${RUN_ID}" --query JobRun.JobRunState --output text)"
  echo "[$(agora)] estado: ${ESTADO}"
  case "${ESTADO}" in
    SUCCEEDED | FAILED | STOPPED | TIMEOUT | ERROR) break ;;
  esac
  sleep 30
done

aws glue get-job-run --job-name "${JOB}" --run-id "${RUN_ID}" --output table \
  --query 'JobRun.{Estado:JobRunState,Inicio:StartedOn,Fim:CompletedOn,Segundos:ExecutionTime,Workers:NumberOfWorkers,Tipo:WorkerType,Versao:GlueVersion,Erro:ErrorMessage}'

BUCKET="$(tf_out nome_bucket)"
echo "Relatório de qualidade:"
aws s3 cp "s3://${BUCKET}/relatorios/qualidade/" - --recursive --exclude "*" --include "*.csv" 2>/dev/null || true

[[ "${ESTADO}" == "SUCCEEDED" ]]
