#!/bin/sh
set -eu

if [ "$#" -ne 2 ]; then
    echo "Uso: $0 <nome-do-job> <nome-do-crawler>" >&2
    exit 2
fi

JOB_NAME=$1
CRAWLER_NAME=$2
REGION=us-east-1

RUN_ID=$(aws glue start-job-run \
    --job-name "${JOB_NAME}" \
    --region "${REGION}" \
    --query JobRunId --output text)
echo "Execução Glue: ${RUN_ID}"

ATTEMPTS=0
while :; do
    STATUS=$(aws glue get-job-run \
        --job-name "${JOB_NAME}" \
        --run-id "${RUN_ID}" \
        --region "${REGION}" \
        --query JobRun.JobRunState --output text)
    printf 'Estado Glue: %s\n' "${STATUS}"
    case "${STATUS}" in
        SUCCEEDED) break ;;
        FAILED|TIMEOUT|ERROR|STOPPED|EXPIRED) exit 1 ;;
        *) sleep 20 ;;
    esac
    ATTEMPTS=$((ATTEMPTS + 1))
    if [ "${ATTEMPTS}" -ge 90 ]; then
        echo "Tempo limite aguardando o job Glue." >&2
        exit 1
    fi
done

aws glue start-crawler --name "${CRAWLER_NAME}" --region "${REGION}"
sleep 10
ATTEMPTS=0
while :; do
    STATUS=$(aws glue get-crawler \
        --name "${CRAWLER_NAME}" \
        --region "${REGION}" \
        --query Crawler.State --output text)
    printf 'Estado crawler: %s\n' "${STATUS}"
    [ "${STATUS}" = "READY" ] && break
    sleep 10
    ATTEMPTS=$((ATTEMPTS + 1))
    if [ "${ATTEMPTS}" -ge 180 ]; then
        echo "Tempo limite aguardando o Crawler." >&2
        exit 1
    fi
done
