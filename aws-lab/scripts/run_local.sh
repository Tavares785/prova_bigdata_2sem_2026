#!/usr/bin/env bash
# Roda o job ETL localmente (sem AWS) sobre um volume pequeno.
# Uso (dentro do container):
#   aws-lab/scripts/run_local.sh [volume=2000] [saida=out/lake]
# Exemplo a partir do host:
#   docker run --rm --network none -v "$PWD/out:/app/out" mercadofacil aws-lab/scripts/run_local.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
VOLUME="${1:-2000}"
OUT="${2:-$ROOT/out/lake}"
DADOS="$ROOT/out/dados_local"

python3 "$ROOT/gerar_dados.py" --modo escala --seed 42 --volume "$VOLUME" --saida "$DADOS/limpo" \
  --formatos events.jsonl products.json reviews.jsonl
python3 "$ROOT/aws-lab/scripts/injetar_sujeira.py" "$DADOS/limpo" "$DADOS/sujo"
python3 "$ROOT/aws-lab/job/etl_job.py" --master "local[2]" --raw_path "$DADOS/sujo" --output_path "$OUT"
python3 "$ROOT/aws-lab/scripts/inspecionar_lake.py" "$OUT"
