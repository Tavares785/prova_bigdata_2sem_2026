#!/usr/bin/env bash
# Interface de execucao (README, secao 3):
#   ./run.sh <estagio> --input <caminho_entrada> --output <caminho_saida>
#   ./run.sh api --input <diretorio> [--port <porta>]
# Estagios: wordcount stream nosql rdd sql ml nlp dw viz pipeline api
#
# Funciona a partir de qualquer diretorio: resolve o proprio local e nao muda o
# diretorio de trabalho (caminhos relativos passados pelo chamador continuam validos).
# Codigos de saida: 0 sucesso; 1 falha de execucao; 2 uso incorreto; 3 entrada inexistente.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd -P)"
export PYTHONPATH="${SCRIPT_DIR}/src${PYTHONPATH:+:${PYTHONPATH}}"

PYTHON_BIN="${PYTHON:-python}"
if ! command -v "${PYTHON_BIN}" >/dev/null 2>&1; then
    PYTHON_BIN=python3
fi

exec "${PYTHON_BIN}" -m mercadofacil.cli "$@"
