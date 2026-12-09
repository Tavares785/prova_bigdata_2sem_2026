#!/usr/bin/env bash
# Interface de Execução da Parte A.
# Uso: ./run.sh <estagio> --input <entrada> --output <saida>
#      ./run.sh api --input <dir> [--port 8000]
set -euo pipefail

# Raiz do repositório = diretório deste script (funciona de qualquer cwd).
RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

export PYTHONPATH="${RAIZ}/src${PYTHONPATH:+:${PYTHONPATH}}"
PYTHON_BIN="${PYTHON:-python3}"

exec "${PYTHON_BIN}" -m mercadofacil.cli "$@"
