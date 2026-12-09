#!/usr/bin/env bash
# Gera o dataset em escala em aws-lab/data/escala/ (pasta não versionada).
# Uso: bash aws-lab/scripts/gerar_escala.sh [VOLUME]
#   sem VOLUME: padrão do gerador (5 milhões de eventos)
#   ex.: bash aws-lab/scripts/gerar_escala.sh 200000   (ensaio rápido)
source "$(dirname "${BASH_SOURCE[0]}")/_comum.sh"

VOLUME="${1:-}"
DESTINO="${LAB}/data/escala"

echo "[$(agora)] gerando dataset em ${DESTINO} (volume: ${VOLUME:-padrão})"
python3 "${RAIZ}/gerar_dados.py" --modo escala --seed 42 --saida "${DESTINO}" ${VOLUME:+--volume "${VOLUME}"}
ls -lh "${DESTINO}"
du -sh "${DESTINO}"
