#!/usr/bin/env bash
# Roda o crawler da gold, espera terminar e lista as tabelas do catálogo.
# Uso: bash aws-lab/scripts/rodar_crawler.sh
source "$(dirname "${BASH_SOURCE[0]}")/_comum.sh"

exigir_credenciais
CRAWLER="$(tf_out glue_crawler)"
BANCO="$(tf_out banco_catalogo)"

aws glue start-crawler --name "${CRAWLER}"
echo "[$(agora)] crawler ${CRAWLER} iniciado"
sleep 20
while [[ "$(aws glue get-crawler --name "${CRAWLER}" --query Crawler.State --output text)" != "READY" ]]; do
  echo "[$(agora)] crawler rodando..."
  sleep 20
done

aws glue get-crawler --name "${CRAWLER}" --output table \
  --query 'Crawler.LastCrawl.{Status:Status,Inicio:StartTime,Erro:ErrorMessage}'
echo "Tabelas em ${BANCO}:"
aws glue get-tables --database-name "${BANCO}" --query 'TableList[].Name' --output table
