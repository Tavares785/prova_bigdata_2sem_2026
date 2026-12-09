#!/bin/sh
set -eu

if [ "$#" -ne 2 ]; then
    echo "Uso: $0 <database-glue> <bucket>" >&2
    exit 2
fi

DATABASE=$1
BUCKET=$2
REGION=us-east-1
ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

run_query() {
    LABEL=$1
    SQL_FILE=$2
    QUERY=$(cat "${SQL_FILE}")
    QUERY_ID=$(aws athena start-query-execution \
        --query-string "${QUERY}" \
        --query-execution-context "Database=${DATABASE}" \
        --result-configuration "OutputLocation=s3://${BUCKET}/athena-results/" \
        --region "${REGION}" \
        --query QueryExecutionId --output text)
    printf '%s query id: %s\n' "${LABEL}" "${QUERY_ID}"

    ATTEMPTS=0
    while :; do
        STATUS=$(aws athena get-query-execution \
            --query-execution-id "${QUERY_ID}" \
            --region "${REGION}" \
            --query QueryExecution.Status.State --output text)
        printf '%s estado: %s\n' "${LABEL}" "${STATUS}"
        case "${STATUS}" in
            SUCCEEDED) break ;;
            FAILED|CANCELLED) exit 1 ;;
            *) sleep 5 ;;
        esac
        ATTEMPTS=$((ATTEMPTS + 1))
        if [ "${ATTEMPTS}" -ge 120 ]; then
            echo "Tempo limite aguardando a consulta Athena." >&2
            exit 1
        fi
    done
    aws athena get-query-execution \
        --query-execution-id "${QUERY_ID}" \
        --region "${REGION}" \
        --query 'QueryExecution.{ScannedBytes:Statistics.DataScannedInBytes,ExecutionTimeMs:Statistics.EngineExecutionTimeInMillis}' \
        --output table
    aws athena get-query-results \
        --query-execution-id "${QUERY_ID}" \
        --region "${REGION}" \
        --query 'ResultSet.Rows[*].Data[*].VarCharValue' \
        --output table
}

run_query unpartitioned "${ROOT_DIR}/athena_unpartitioned.sql"
run_query partitioned "${ROOT_DIR}/athena_partitioned.sql"
