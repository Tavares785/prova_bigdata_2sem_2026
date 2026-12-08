"""Job ETL da MercadoFacil: raw -> silver (+ quarentena) -> gold.

Roda no AWS Glue 4.0 (Spark 3.3, ``glueetl``) e localmente (PySpark 3.5.1, container
da prova), com os mesmos parâmetros:

    --raw <dir|s3://.../raw> --silver <...> --gold <...> [--quarentena <...>]

* raw: arquivos do gerador sem alteração (``events.jsonl`` e ``products.parquet``).
* silver: ``events`` em Parquet tipado e validado, com ``dt`` (data UTC de ``ts``) e
  particionado por ``mes`` (AAAA-MM). Na escala padrão há ~3 472 dias com ~25 KB de
  Parquet cada; partição diária criaria milhares de arquivos pequenos.
* quarentena: registros rejeitados com a coluna ``motivo`` (uma regra por registro, a
  primeira violada na ordem de ``REGRAS``) e o registro original em ``raw_line``.
* gold: ``receita_por_categoria`` (mesma regra do estágio ``sql``), ``receita_diaria`` e
  ``funil_por_tipo``.

As regras estão documentadas em ``aws-lab/REGRAS_SILVER.md``. Não usa ``awsglue``: o
``getResolvedOptions`` do Glue é substituído por ``argparse`` com ``parse_known_args``
(o Glue acrescenta argumentos próprios, como ``--JOB_NAME``), o que permite o mesmo
script nos dois ambientes.
"""
from __future__ import annotations

import argparse
import os
import sys
from typing import List, Optional, Tuple

from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F

TIPOS_VALIDOS = ("view", "add_to_cart", "purchase")
PRECO_MAXIMO = 1_000_000.0

# (motivo, condição de REJEIÇÃO sobre as colunas já convertidas). Ordem fixa.
REGRAS: List[Tuple[str, str]] = [
    ("json_invalido", "_corrupt IS NOT NULL OR raw_event IS NULL"),
    ("event_id_nulo", "event_id IS NULL OR trim(event_id) = ''"),
    ("user_id_invalido", "user_id IS NULL"),
    ("product_id_invalido", "product_id IS NULL"),
    ("event_type_fora_do_dominio", "event_type IS NULL OR event_type NOT IN ('view','add_to_cart','purchase')"),
    ("price_invalido", f"price IS NULL OR isnan(price) OR price <= 0 OR price > {PRECO_MAXIMO}"),
    ("ts_invalido", "ts IS NULL OR ts <= 0"),
]


def criar_sessao(app: str = "mercadofacil-etl") -> SparkSession:
    sessao = (
        SparkSession.builder.appName(app)
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.sources.partitionOverwriteMode", "dynamic")
        # só tem efeito na execução local (no Glue a JVM já existe); 1 GB estoura com 5 M eventos
        .config("spark.driver.memory", os.environ.get("ETL_DRIVER_MEMORY", "2g"))
        .getOrCreate()
    )
    sessao.sparkContext.setLogLevel("ERROR")
    return sessao


def _caminho(base: str, nome: str) -> str:
    return base.rstrip("/") + "/" + nome


def ler_eventos_brutos(spark: SparkSession, raw: str) -> DataFrame:
    """Lê ``events.jsonl`` como texto e converte cada campo com tolerância a erro.

    Ler como texto (e não com ``spark.read.json``) preserva a linha original para a
    quarentena e permite distinguir JSON inválido de campo com tipo errado.
    """
    linhas = spark.read.text(_caminho(raw, "events.jsonl")).withColumnRenamed("value", "raw_line")
    linhas = linhas.filter(F.trim(F.col("raw_line")) != "")
    esquema = "event_id STRING, user_id STRING, product_id STRING, event_type STRING, price STRING, ts STRING"
    j = F.from_json(F.col("raw_line"), esquema, {"mode": "PERMISSIVE"})
    df = linhas.withColumn("raw_event", j)
    # get_json_object(..., "$") devolve nulo quando a linha não é JSON válido
    valido_json = F.get_json_object(F.col("raw_line"), "$").isNotNull() & F.trim(F.col("raw_line")).startswith("{")
    df = df.withColumn("_corrupt", F.when(~valido_json, F.col("raw_line")))

    def inteiro(c):
        # aceita 1036 e "1036"; rejeita 10.5, "abc" e booleanos
        s = F.col(f"raw_event.{c}")
        return F.when(s.rlike(r"^-?\d+$"), s.cast("long"))

    return df.select(
        "raw_line", "raw_event", "_corrupt",
        F.col("raw_event.event_id").alias("event_id"),
        inteiro("user_id").alias("user_id"),
        inteiro("product_id").alias("product_id"),
        F.col("raw_event.event_type").alias("event_type"),
        F.col("raw_event.price").cast("double").alias("price"),
        inteiro("ts").alias("ts"),
    )


def classificar(df: DataFrame) -> DataFrame:
    """Adiciona ``motivo``: a primeira regra violada, ou nulo se o registro é válido."""
    motivo = F.lit(None).cast("string")
    for nome, condicao in reversed(REGRAS):
        motivo = F.when(F.expr(condicao), F.lit(nome)).otherwise(motivo)
    return df.withColumn("motivo", motivo)


def separar(df: DataFrame) -> Tuple[DataFrame, DataFrame]:
    """Devolve (silver, quarentena). Duplicatas por ``event_id`` entre os válidos vão para a
    quarentena com motivo ``duplicata_event_id``; fica a primeira por ``ts`` e linha original."""
    df = classificar(df)
    validos = df.filter(F.col("motivo").isNull())
    janela = Window.partitionBy("event_id").orderBy(F.col("ts").asc(), F.col("raw_line").asc())
    validos = validos.withColumn("_ordem", F.row_number().over(janela))
    duplicatas = validos.filter(F.col("_ordem") > 1).withColumn("motivo", F.lit("duplicata_event_id"))
    silver = (
        validos.filter(F.col("_ordem") == 1)
        .select(
            "event_id",
            F.col("user_id").cast("long").alias("user_id"),
            F.col("product_id").cast("long").alias("product_id"),
            "event_type",
            F.col("price").cast("decimal(18,2)").alias("price"),
            F.col("ts").cast("long").alias("ts"),
        )
        .withColumn("dt", F.to_date(F.from_unixtime(F.col("ts"))))
        .withColumn("mes", F.date_format(F.col("dt"), "yyyy-MM"))
    )
    quarentena = (
        df.filter(F.col("motivo").isNotNull()).select("motivo", "raw_line")
        .unionByName(duplicatas.select("motivo", "raw_line"))
    )
    return silver, quarentena


def construir_gold(silver: DataFrame, produtos: DataFrame) -> dict:
    compras = silver.filter(F.col("event_type") == "purchase")
    cat = produtos.select(F.col("product_id").cast("long").alias("product_id"), "category")
    receita_categoria = (
        compras.join(cat, "product_id")
        .groupBy("category").agg(F.sum("price").cast("decimal(18,2)").alias("revenue"))
        .orderBy("category")
    )
    receita_diaria = (
        compras.groupBy("dt")
        .agg(F.sum("price").cast("decimal(18,2)").alias("revenue"), F.count(F.lit(1)).alias("purchases"))
        .orderBy("dt")
    )
    funil = silver.groupBy("event_type").agg(F.count(F.lit(1)).alias("events")).orderBy("event_type")
    return {"receita_por_categoria": receita_categoria, "receita_diaria": receita_diaria, "funil_por_tipo": funil}


def executar(spark: SparkSession, raw: str, silver_dir: str, gold_dir: str, quarentena_dir: Optional[str] = None) -> dict:
    quarentena_dir = quarentena_dir or _caminho(silver_dir.rstrip("/").rsplit("/", 1)[0], "quarentena")
    brutos = ler_eventos_brutos(spark, raw)  # sem cache: 5 M linhas com o texto original não cabem no heap local
    silver, quarentena = separar(brutos)
    silver.repartition("mes").write.mode("overwrite").partitionBy("mes").parquet(_caminho(silver_dir, "events"))
    quarentena.write.mode("overwrite").json(quarentena_dir)

    silver_lida = spark.read.parquet(_caminho(silver_dir, "events"))
    produtos = spark.read.parquet(_caminho(raw, "products.parquet"))
    tabelas = construir_gold(silver_lida, produtos)
    for nome, tabela in tabelas.items():
        tabela.coalesce(1).write.mode("overwrite").parquet(_caminho(gold_dir, nome))

    q = spark.read.schema("motivo STRING, raw_line STRING").json(quarentena_dir)
    return {
        "raw_linhas": spark.read.text(_caminho(raw, "events.jsonl")).filter(F.trim("value") != "").count(),
        "silver_linhas": silver_lida.count(),
        "quarentena_por_motivo": {r["motivo"]: r["n"] for r in q.groupBy("motivo").agg(F.count(F.lit(1)).alias("n")).collect()},
    }


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--raw", required=True)
    p.add_argument("--silver", required=True)
    p.add_argument("--gold", required=True)
    p.add_argument("--quarentena", default=None)
    args, _ignorados = p.parse_known_args(argv)  # o Glue acrescenta --JOB_NAME etc.
    spark = criar_sessao()
    resumo = executar(spark, args.raw, args.silver, args.gold, args.quarentena)
    print("resumo:", resumo)
    return 0


if __name__ == "__main__":
    # O Glue marca a execução como FAILED ("SystemExit: 0") se o script chamar
    # sys.exit(), mesmo com código 0. Por isso só sai explicitamente em caso de erro.
    codigo = main()
    if codigo:
        sys.exit(codigo)
