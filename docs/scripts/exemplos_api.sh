#!/usr/bin/env bash
# Sobe a API sobre as saídas reais da amostra e grava as requisições e
# respostas usadas como exemplo em docs/api.md.
#
# Uso (na raiz do repositório):  bash docs/scripts/exemplos_api.sh [porta]
# Saída: docs/dados/api_exemplos.txt
set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PORTA="${1:-8000}"
DADOS="$(mktemp -d)"
DESTINO="${RAIZ}/docs/dados/api_exemplos.txt"

PIPELINE_INTERMEDIARIOS="${DADOS}" "${RAIZ}/run.sh" pipeline \
  --input "${RAIZ}/data/amostra" --output "${DADOS}/pipeline_summary.json" 2>/dev/null

"${RAIZ}/run.sh" api --input "${DADOS}" --port "${PORTA}" 2>/dev/null &
PID=$!
trap 'kill ${PID} 2>/dev/null || true; rm -rf "${DADOS}"' EXIT

inicio=$(date +%s.%N)
until curl -s "localhost:${PORTA}/health" >/dev/null; do sleep 0.1; done
pronta=$(python3 -c "print(f'{$(date +%s.%N) - ${inicio}:.2f}')")

{
  echo "# API pronta em ${pronta} s após o início do processo"
  chamar() {
    echo
    echo "\$ curl -s -i $* (resumido: status, Content-Type, Allow e corpo)"
    curl -s -i "$@" | tr -d '\r' | grep -E '^(HTTP/|Content-Type|Allow)|^[\[{]'
  }
  chamar "localhost:${PORTA}/health"
  chamar "localhost:${PORTA}/receita-por-categoria"
  chamar "localhost:${PORTA}/receita-por-categoria/livros"
  chamar "localhost:${PORTA}/receita-por-categoria/xyz"
  chamar "localhost:${PORTA}/top-categorias"
  chamar "localhost:${PORTA}/resumo"
  chamar -X POST "localhost:${PORTA}/resumo"
  chamar -X DELETE "localhost:${PORTA}/top-categorias"
  chamar "localhost:${PORTA}/nada"
  chamar "localhost:${PORTA}/health/?x=1"
} > "${DESTINO}"
echo "gravado ${DESTINO}"
