#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [ "$#" -lt 1 ]; then
  echo "Uso: ./run.sh <estagio> --input <entrada> --output <saida>" >&2
  exit 2
fi

STAGE="$1"
shift

case "$STAGE" in
  wordcount|stream|nosql|rdd|sql|ml|nlp|dw|viz|pipeline|api)
    SCRIPT="$ROOT/src/$STAGE.py"
    if [ ! -f "$SCRIPT" ]; then
      echo "ERRO: o estágio '$STAGE' ainda não existe em src/" >&2
      exit 2
    fi
    exec python3 "$SCRIPT" "$@"
    ;;
  *)
    echo "ERRO: estágio desconhecido: $STAGE" >&2
    exit 2
    ;;
esac
