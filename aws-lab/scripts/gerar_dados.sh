#!/usr/bin/env bash
# Gera o dataset. Uso: aws-lab/scripts/gerar_dados.sh [volume]   (padrão 5000000)
# Rode primeiro com volume pequeno (ex.: 20000) e só depois com o completo.
set -euo pipefail
RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
VOLUME="${1:-5000000}"
python "$RAIZ/gerar_dados.py" --modo escala --seed 42 --volume "$VOLUME" --saida "$RAIZ/aws-lab/data/escala"
du -b "$RAIZ"/aws-lab/data/escala/*