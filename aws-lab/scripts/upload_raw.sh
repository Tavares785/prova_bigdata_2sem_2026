#!/usr/bin/env bash
# Envia o dataset em escala SEM ALTERAÇÃO para s3://<bucket>/raw/ e mostra o
# volume total (evidência 3).
# Uso: bash aws-lab/scripts/upload_raw.sh [ORIGEM]   (padrão: aws-lab/data/escala)
source "$(dirname "${BASH_SOURCE[0]}")/_comum.sh"
source "$(dirname "${BASH_SOURCE[0]}")/montar_raw.sh"

ORIGEM="${1:-${LAB}/data/escala}"
exigir_credenciais
BUCKET="$(tf_out nome_bucket)"

echo "[$(agora)] enviando ${ORIGEM} para s3://${BUCKET}/raw/"
for arquivo in "${!MAPA_RAW[@]}"; do
  if [[ -f "${ORIGEM}/${arquivo}" ]]; then
    aws s3 cp "${ORIGEM}/${arquivo}" "s3://${BUCKET}/raw/${MAPA_RAW[$arquivo]}/${arquivo}" --only-show-errors
    echo "  ok raw/${MAPA_RAW[$arquivo]}/${arquivo}"
  fi
done

echo "[$(agora)] conteúdo de raw/:"
aws s3 ls "s3://${BUCKET}/raw/" --recursive --summarize --human-readable
