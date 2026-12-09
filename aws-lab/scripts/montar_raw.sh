#!/usr/bin/env bash
# Mapeia os arquivos planos do gerador para o layout da camada raw:
#   <base>/<formato>/<arquivo>   (ex.: events/jsonl/events.jsonl)
# Uma pasta por formato evita que uma tabela JSON do Athena leia um Parquet.
#
# Uso local:  bash aws-lab/scripts/montar_raw.sh <dir_gerador> <dir_raw>
# (o upload_raw.sh usa a mesma tabela de mapeamento, definida aqui)

declare -A MAPA_RAW=(
  [events.jsonl]="events/jsonl"
  [events.parquet]="events/parquet"
  [products.json]="products/json"
  [products.parquet]="products/parquet"
  [reviews.jsonl]="reviews/jsonl"
  [features.parquet]="features/parquet"
  [titles.txt]="titles/txt"
)

if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
  set -euo pipefail
  ORIGEM="${1:?informe o diretório gerado pelo gerar_dados.py}"
  DESTINO="${2:?informe o diretório raw de destino}"
  for arquivo in "${!MAPA_RAW[@]}"; do
    if [[ -f "${ORIGEM}/${arquivo}" ]]; then
      mkdir -p "${DESTINO}/${MAPA_RAW[$arquivo]}"
      cp "${ORIGEM}/${arquivo}" "${DESTINO}/${MAPA_RAW[$arquivo]}/${arquivo}"
    fi
  done
  echo "raw local montado em ${DESTINO}"
fi
