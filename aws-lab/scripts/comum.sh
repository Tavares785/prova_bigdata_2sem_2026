# Variáveis comuns. Uso: source aws-lab/scripts/comum.sh
# Lê os outputs do Terraform; as credenciais vêm do ambiente (AWS Details do Lab).
set -euo pipefail
RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
INFRA="$RAIZ/aws-lab/infra"
export AWS_DEFAULT_REGION="${AWS_DEFAULT_REGION:-us-east-1}"
tf_out() { terraform -chdir="$INFRA" output -raw "$1"; }