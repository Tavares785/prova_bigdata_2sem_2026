"""Métricas reais usadas em docs/fundamentos.md (EV-LOC-04).

Uso (no container):  python scripts/metricas_fundamentos.py data/amostra aws-lab/data/escala
Lê os arquivos em streaming (linha a linha) para caber na memória da VM.
"""
from __future__ import annotations

import json
import math
import sys
from collections import Counter
from pathlib import Path

import pyarrow.parquet as pq

MiB = 1024 * 1024
BLOCO = 128 * MiB
REPLICACAO = 3


def contar_linhas(caminho: Path) -> int:
    n = 0
    with open(caminho, "rb") as fh:
        for linha in fh:
            if linha.strip():
                n += 1
    return n


def perfil_eventos(caminho: Path):
    tipos, usuarios, produtos = Counter(), set(), set()
    ts_min, ts_max, n = None, None, 0
    with open(caminho, "rb") as fh:
        for linha in fh:
            if not linha.strip():
                continue
            e = json.loads(linha)
            n += 1
            tipos[e["event_type"]] += 1
            usuarios.add(e["user_id"])
            produtos.add(e["product_id"])
            ts_min = e["ts"] if ts_min is None else min(ts_min, e["ts"])
            ts_max = e["ts"] if ts_max is None else max(ts_max, e["ts"])
    return n, tipos, len(usuarios), len(produtos), ts_min, ts_max


def hdfs(tamanho: int):
    blocos = math.ceil(tamanho / BLOCO)
    ultimo = tamanho - (blocos - 1) * BLOCO
    return blocos, ultimo, blocos * REPLICACAO, tamanho * REPLICACAO


def relatorio(base: Path) -> None:
    print(f"## {base}")
    total = 0
    for f in sorted(p for p in base.iterdir() if p.is_file()):
        total += f.stat().st_size
        print(f"arquivo {f.name}: {f.stat().st_size} bytes ({f.stat().st_size / MiB:.2f} MiB)")
    print(f"total_bytes: {total} ({total / MiB:.2f} MiB)")
    n, tipos, nu, npd, t0, t1 = perfil_eventos(base / "events.jsonl")
    print(f"eventos: {n}")
    print("eventos_por_tipo: " + ", ".join(f"{k}={v} ({v / n * 100:.2f}%)" for k, v in sorted(tipos.items())))
    print(f"usuarios_distintos: {nu}")
    print(f"produtos_distintos_nos_eventos: {npd}")
    print(f"ts_min: {t0}  ts_max: {t1}  intervalo_horas: {(t1 - t0) / 3600:.2f}  eventos_por_segundo: {n / max(1, t1 - t0 + 60):.4f}")
    if (base / "products.parquet").exists():
        print(f"produtos: {pq.ParquetFile(base / 'products.parquet').metadata.num_rows}")
    if (base / "reviews.jsonl").exists():
        print(f"reviews: {contar_linhas(base / 'reviews.jsonl')}")
    if (base / "titles.txt").exists():
        print(f"titulos: {contar_linhas(base / 'titles.txt')}")
    tam = (base / "events.jsonl").stat().st_size
    print(f"bytes_por_evento_jsonl: {tam / n:.2f}")
    if (base / "events.parquet").exists():
        tp = (base / "events.parquet").stat().st_size
        print(f"razao_parquet_sobre_jsonl: {tp / tam:.4f}")
    b, ultimo, fis, bruto = hdfs(tam)
    print(f"HDFS events.jsonl: tamanho={tam} B; blocos_128MiB={b} (ceil({tam}/{BLOCO})); "
          f"ultimo_bloco={ultimo} B ({ultimo / MiB:.2f} MiB); replicas_de_bloco={fis}; "
          f"espaco_bruto={bruto} B ({bruto / MiB:.2f} MiB = {bruto / 1024**3:.3f} GiB)")
    print()


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        relatorio(Path(arg))
