#!/usr/bin/env python3
"""Executa o job ETL localmente (sem AWS) e confere a gold com o estágio ``sql``.

Uso (no container da prova, sem rede):
    python aws-lab/scripts/run_local.py --raw aws-lab/data/pequeno --saida /tmp/etl-local

Grava silver/, quarentena/ e gold/ em ``--saida`` e imprime as tabelas gold e a
comparação de ``receita_por_categoria`` com ``mercadofacil.stages.sql`` sobre os mesmos
arquivos (EV-LOC-03).
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "aws-lab" / "job"))
sys.path.insert(0, str(RAIZ / "src"))

import etl_job  # noqa: E402
from mercadofacil.stages import sql as estagio_sql  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--raw", required=True)
    p.add_argument("--saida", required=True)
    a = p.parse_args()
    raw, saida = Path(a.raw).resolve(), Path(a.saida).resolve()
    spark = etl_job.criar_sessao("mercadofacil-etl-local")
    t0 = time.time()
    resumo = etl_job.executar(spark, str(raw), str(saida / "silver"), str(saida / "gold"), str(saida / "quarentena"))
    dur = time.time() - t0
    print(f"job_local_segundos: {dur:.2f}")
    print(f"resumo: {resumo}")
    for nome in ("receita_por_categoria", "receita_diaria", "funil_por_tipo"):
        df = spark.read.parquet(str(saida / "gold" / nome))
        linhas = df.orderBy(df.columns[0]).collect()
        print(f"## gold/{nome} ({len(linhas)} linhas)")
        for r in linhas[:40]:
            print("  " + ",".join(str(v) for v in r))
    gold = {r["category"]: r["revenue"] for r in spark.read.parquet(str(saida / "gold" / "receita_por_categoria")).collect()}
    sql = dict(estagio_sql.receita_por_categoria(raw, spark))
    iguais = gold == sql
    print(f"comparacao_gold_vs_estagio_sql: {'IGUAIS' if iguais else 'DIFERENTES'}")
    for c in sorted(set(gold) | set(sql)):
        print(f"  {c}: gold={gold.get(c)} sql={sql.get(c)}")
    return 0 if iguais else 1


if __name__ == "__main__":
    sys.exit(main())
