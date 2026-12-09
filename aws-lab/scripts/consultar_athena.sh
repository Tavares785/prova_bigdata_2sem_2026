#!/usr/bin/env bash
# Executa um arquivo .sql no Athena e mostra o resultado, o volume escaneado
# e o tempo (evidência 5 e comparação de organização física em nuvem.md).
# Uso: bash aws-lab/scripts/consultar_athena.sh aws-lab/scripts/consultas/01_gold_receita_por_categoria.sql
source "$(dirname "${BASH_SOURCE[0]}")/_comum.sh"

ARQUIVO="${1:?informe o arquivo .sql}"
exigir_credenciais
WG="$(tf_out athena_workgroup)"
BANCO="$(tf_out banco_catalogo)"

ID="$(aws athena start-query-execution --work-group "${WG}" \
  --query-execution-context "Database=${BANCO}" \
  --query-string "file://${ARQUIVO}" --query QueryExecutionId --output text)"
echo "[$(agora)] consulta ${ID} ($(basename "${ARQUIVO}"))"

while true; do
  ESTADO="$(aws athena get-query-execution --query-execution-id "${ID}" --query QueryExecution.Status.State --output text)"
  case "${ESTADO}" in
    SUCCEEDED | FAILED | CANCELLED) break ;;
  esac
  sleep 2
done

aws athena get-query-execution --query-execution-id "${ID}" --output table \
  --query 'QueryExecution.{Estado:Status.State,Erro:Status.StateChangeReason,BytesEscaneados:Statistics.DataScannedInBytes,TempoMotorMs:Statistics.EngineExecutionTimeInMillis,TempoTotalMs:Statistics.TotalExecutionTimeInMillis}'

if [[ "${ESTADO}" == "SUCCEEDED" ]]; then
  aws athena get-query-results --query-execution-id "${ID}" --output text \
    --query 'ResultSet.Rows[].Data[].VarCharValue' | head -50
fi
[[ "${ESTADO}" == "SUCCEEDED" ]]
