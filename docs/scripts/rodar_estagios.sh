#!/usr/bin/env bash
# Roda os estágios da Parte A sobre um diretório de dados e registra o tempo
# de cada um. Usado para gerar os números de docs/analise.md e docs/fundamentos.md.
#
# Uso:
#   bash docs/scripts/rodar_estagios.sh <dir_dados> <dir_saida> [estagios...]
# Exemplos:
#   bash docs/scripts/rodar_estagios.sh data/amostra docs/dados/amostra
#   bash docs/scripts/rodar_estagios.sh aws-lab/data/escala docs/dados/escala sql rdd ml nlp dw viz
#
# Sem lista de estágios, roda todos (exceto api, que é um serviço) e o pipeline.
# Grava <dir_saida>/tempos.csv com estagio,segundos,codigo_saida.
set -uo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DADOS="$1"
SAIDA="$2"
shift 2
ESTAGIOS=("$@")
if [[ ${#ESTAGIOS[@]} -eq 0 ]]; then
  ESTAGIOS=(wordcount stream nosql rdd sql ml nlp dw viz pipeline)
fi

mkdir -p "${SAIDA}"
LOGS="$(mktemp -d)"   # logs do Spark ficam fora do repositório
echo "estagio,segundos,codigo_saida" > "${SAIDA}/tempos.csv"

entrada_de() {
  case "$1" in
    wordcount) echo "${DADOS}/titles.txt" ;;
    stream|rdd) echo "${DADOS}/events.jsonl" ;;
    nosql) echo "${DADOS}/products.json" ;;
    sql|pipeline) echo "${DADOS}" ;;
    ml) echo "${DADOS}/features.parquet" ;;
    nlp) echo "${DADOS}/reviews.jsonl" ;;
    dw) echo "${SAIDA}/revenue_by_category.csv" ;;
    viz) echo "${SAIDA}/top_categories.csv" ;;
  esac
}

saida_de() {
  case "$1" in
    wordcount) echo "wordcount.csv" ;;
    stream) echo "event_counts.csv" ;;
    nosql) echo "catalog_query.json" ;;
    rdd) echo "revenue_by_user.csv" ;;
    sql) echo "revenue_by_category.csv" ;;
    ml) echo "ml_metrics.json" ;;
    nlp) echo "sentiment.csv" ;;
    dw) echo "top_categories.csv" ;;
    viz) echo "dashboard_dataset.csv" ;;
    pipeline) echo "pipeline_summary.json" ;;
  esac
}

for estagio in "${ESTAGIOS[@]}"; do
  inicio=$(date +%s.%N)
  "${RAIZ}/run.sh" "${estagio}" --input "$(entrada_de "${estagio}")" \
    --output "${SAIDA}/$(saida_de "${estagio}")" 2> "${LOGS}/${estagio}.log"
  codigo=$?
  fim=$(date +%s.%N)
  segundos=$(python3 -c "print(f'{${fim} - ${inicio}:.1f}')")
  echo "${estagio},${segundos},${codigo}" >> "${SAIDA}/tempos.csv"
  echo "${estagio}: ${segundos} s (código ${codigo})"
  if [[ ${codigo} -ne 0 ]]; then tail -5 "${LOGS}/${estagio}.log"; fi
done
