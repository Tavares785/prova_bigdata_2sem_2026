#!/usr/bin/env bash
# Apaga TODOS os objetos do bucket. Exige digitar o nome do bucket para confirmar.
source "$(dirname "$0")/comum.sh"
BUCKET="$(tf_out bucket_name)"
aws s3 ls "s3://$BUCKET/" --recursive --summarize | tail -2
read -r -p "Digite o nome do bucket ($BUCKET) para apagar todos os objetos: " RESPOSTA
if [ "$RESPOSTA" != "$BUCKET" ]; then echo "nome diferente; nada foi apagado"; exit 1; fi
aws s3 rm "s3://$BUCKET" --recursive