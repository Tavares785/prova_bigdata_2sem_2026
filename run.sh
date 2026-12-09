#!/usr/bin/env bash
# Interface de Execução da prova:
#   ./run.sh <estagio> --input <entrada> --output <saida>
#   ./run.sh api --input <diretorio> [--port <porta>]
# Funciona a partir de qualquer diretório: localiza o código pelo caminho do script.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PYTHONPATH="${SCRIPT_DIR}/src${PYTHONPATH:+:${PYTHONPATH}}"

PYTHON_BIN="${PYTHON_BIN:-python3}"
exec "${PYTHON_BIN}" -m mercadofacil "$@"
