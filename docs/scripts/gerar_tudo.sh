#!/usr/bin/env bash
# Recalcula, do zero, todos os números, tabelas e imagens da Parte C.
#
# Uso (na raiz do repositório, com o requirements.txt + matplotlib e duckdb):
#   bash docs/scripts/gerar_tudo.sh            # amostra + escala (5 M eventos)
#   ESCALA=200000 bash docs/scripts/gerar_tudo.sh   # escala menor
#
# Requer ~1 GB livre em aws-lab/data/ (não versionado) e ~4 GB de RAM para
# gerar 5 milhões de eventos (o gerador monta tudo em memória).
set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "${RAIZ}"
ESCALA="${ESCALA:-5000000}"
DADOS_ESCALA="aws-lab/data/escala"
TEMPOS="docs/dados/escala/tempos_escala.csv"

cronometrar() {   # cronometrar <nome> <comando...>
  local nome="$1"; shift
  local inicio fim
  inicio=$(date +%s.%N)
  "$@"
  fim=$(date +%s.%N)
  python3 -c "print('${nome},' + f'{${fim} - ${inicio}:.1f}')" >> "${TEMPOS}"
}

echo "== amostra: estágios da Parte A"
bash docs/scripts/rodar_estagios.sh data/amostra docs/dados/amostra

mkdir -p docs/dados/escala
echo "etapa,segundos" > "${TEMPOS}"

echo "== escala: geração (${ESCALA} eventos)"
cronometrar gerar_dados python3 gerar_dados.py --modo escala --seed 42 --volume "${ESCALA}" --saida "${DADOS_ESCALA}"

echo "== escala: estágios (stream e pipeline ficam de fora; ver docs/dados/README.md)"
# As saídas completas ficam fora do repositório (sentiment.csv tem 1,25 M linhas);
# só as pequenas são copiadas para docs/dados/escala/.
SAIDAS_ESCALA="aws-lab/data/saidas_escala"
bash docs/scripts/rodar_estagios.sh "${DADOS_ESCALA}" "${SAIDAS_ESCALA}" wordcount nosql sql rdd ml nlp dw viz
for arquivo in tempos.csv wordcount.csv catalog_query.json revenue_by_user.csv \
               revenue_by_category.csv ml_metrics.json top_categories.csv dashboard_dataset.csv; do
  cp "${SAIDAS_ESCALA}/${arquivo}" docs/dados/escala/
done

echo "== escala: job ETL da Parte B, localmente"
rm -rf aws-lab/data/raw_escala aws-lab/data/saida_escala
bash aws-lab/scripts/montar_raw.sh "${DADOS_ESCALA}" aws-lab/data/raw_escala
cronometrar etl_local python3 aws-lab/job/etl_mercadofacil.py \
  --entrada aws-lab/data/raw_escala --saida aws-lab/data/saida_escala

echo "== números, modelo dimensional, gráficos, diagrama e API"
python3 docs/scripts/calcular_numeros.py \
  --amostra data/amostra --saidas-amostra docs/dados/amostra \
  --escala "${DADOS_ESCALA}" --saidas-escala "${SAIDAS_ESCALA}" \
  --etl-escala aws-lab/data/saida_escala
python3 docs/scripts/testar_modelo_dimensional.py --dados data/amostra \
  --saidas docs/dados/amostra --destino docs/dados/amostra/modelo_dimensional_consulta.csv
python3 docs/scripts/testar_modelo_dimensional.py --dados "${DADOS_ESCALA}" \
  --saidas "${SAIDAS_ESCALA}" --destino docs/dados/escala/modelo_dimensional_consulta.csv
python3 docs/scripts/gerar_graficos.py
dot -Tpng -Gdpi=130 docs/img/arquitetura.dot -o docs/img/arquitetura.png
bash docs/scripts/exemplos_api.sh
echo "concluído"
