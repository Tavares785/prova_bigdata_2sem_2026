#!/usr/bin/env bash
# Roda o job ETL LOCALMENTE (sem AWS) sobre um volume pequeno e confere a
# gold contra o estágio sql da Parte A, sobre os mesmos dados.
#
# Uso (WSL ou dentro do container da Parte A):
#   bash aws-lab/scripts/rodar_local.sh [VOLUME]      (padrão 100000)
#   bash aws-lab/scripts/rodar_local.sh sujos         (dados sujos de propósito)
# No container:
#   docker build -t mercadofacil .
#   docker run --rm -v "$PWD":/app mercadofacil bash aws-lab/scripts/rodar_local.sh 100000
source "$(dirname "${BASH_SOURCE[0]}")/_comum.sh"

PARAM="${1:-100000}"
BASE="${LOCAL_BASE:-${LAB}/data/local}"
SAIDA="${BASE}/saida"
rm -rf "${SAIDA}"

if [[ "${PARAM}" == "sujos" ]]; then
  RAW="${LAB}/job/fixtures/sujos"
else
  GERADO="${BASE}/gerado_${PARAM}"
  RAW="${BASE}/raw_${PARAM}"
  if [[ ! -f "${GERADO}/events.jsonl" ]]; then
    python3 "${RAIZ}/gerar_dados.py" --modo escala --seed 42 --volume "${PARAM}" --saida "${GERADO}"
  fi
  bash "${LAB}/scripts/montar_raw.sh" "${GERADO}" "${RAW}"
fi

echo "[$(agora)] rodando o job local: ${RAW} -> ${SAIDA}"
INICIO=$(date +%s)
python3 "${LAB}/job/etl_mercadofacil.py" --entrada "${RAW}" --saida "${SAIDA}"
echo "[$(agora)] job local terminou em $(( $(date +%s) - INICIO )) s"

if [[ "${PARAM}" != "sujos" ]]; then
  echo "[$(agora)] estágio sql da Parte A sobre os mesmos dados"
  "${RAIZ}/run.sh" sql --input "${GERADO}" --output "${BASE}/revenue_by_category_sql.csv"
  python3 "${LAB}/scripts/validar_gold_local.py" --saida "${SAIDA}" --csv-sql "${BASE}/revenue_by_category_sql.csv"
else
  python3 "${LAB}/scripts/validar_gold_local.py" --saida "${SAIDA}"
fi
