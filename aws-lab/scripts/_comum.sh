#!/usr/bin/env bash
# Funções e variáveis compartilhadas pelos scripts da Parte B (bash / WSL).
# Uso: "source" no início de cada script.
set -euo pipefail

LAB="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RAIZ="$(cd "${LAB}/.." && pwd)"
INFRA="${LAB}/infra"

# O Learner Lab só libera us-east-1.
export AWS_REGION="${AWS_REGION:-us-east-1}"
export AWS_DEFAULT_REGION="${AWS_REGION}"

# Lê um output do Terraform (exige "terraform apply" já feito).
tf_out() {
  terraform -chdir="${INFRA}" output -raw "$1"
}

# Falha cedo, com mensagem clara, se as credenciais do Lab expiraram.
exigir_credenciais() {
  if ! aws sts get-caller-identity --query Arn --output text >/dev/null 2>&1; then
    echo "ERRO: credenciais AWS ausentes ou expiradas." >&2
    echo "Copie de novo o bloco de 'AWS Details > Show' do Learner Lab para ~/.aws/credentials." >&2
    exit 1
  fi
}

agora() {
  date '+%Y-%m-%d %H:%M:%S %Z'
}
