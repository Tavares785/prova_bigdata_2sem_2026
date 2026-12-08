#!/usr/bin/env bash
# Fim de sessão: esvazia o bucket (com confirmação) e roda terraform destroy.
source "$(dirname "$0")/comum.sh"
"$(dirname "$0")/esvaziar_bucket.sh"
date -Iseconds
terraform -chdir="$INFRA" destroy
date -Iseconds