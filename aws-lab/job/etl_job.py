"""Job ETL da MercadoFacil: raw -> silver (+ quarentena) -> gold.

Roda em dois ambientes com o MESMO código:

* AWS Glue 4.0 (glueetl, Spark 3.3, Python 3.10), com caminhos s3://
    --raw_path s3://<bucket>/raw/  --output_path s3://<bucket>/
* Local (container da prova), com caminhos em disco
    python aws-lab/job/etl_job.py --raw_path data/amostra --output_path out/lake

Só usa PySpark puro (sem awsglue), por isso não depende do runtime do Glue.

Camadas gravadas em <output_path>:
  silver/events/        Parquet tipado, particionado por event_type
  silver/products/      Parquet tipado
  silver/reviews/       Parquet tipado
  quarentena/<tabela>/  registros rejeitados, com o texto original e o motivo
  gold/receita_por_categoria/   receita e nº de compras por categoria
  gold/funil_por_categoria/     views, carrinhos, compras e taxas de conversão
  gold/receita_mensal/          receita por mês e categoria (particionada por ano)
As regras estão documentadas em aws-lab/REGRAS_SILVER.md.
"""
from __future__ import annotations

import argparse
import json
import sys
import time

from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F
from pyspark.sql.types import StringType, StructField, StructType

EVENT_TYPES = ["view", "add_to_cart", "purchase"]
MAX_PRICE = 100_000.00  # teto de sanidade para preço (R$); acima disso é erro de digitação/sistema

EVENTS_COLS = ["event_id", "user_id", "product_id", "event_type", "price", "ts"]
PRODUCTS_COLS = ["product_id", "category", "brand", "price", "title"]
REVIEWS_COLS = ["review_id", "product_id", "rating", "text"]


# ---------------------------------------------------------------------------
# Utilitários
# ---------------------------------------------------------------------------
def parse_args(argv):
    p = argparse.ArgumentParser()
    p.add_argument("--raw_path", required=True,
                   help="diretório com os arquivos brutos (layout plano: <raw>/events.jsonl ...)")
    # Caminhos explícitos (opcionais). No S3 cada arquivo fica numa pasta própria
    # (raw/events_jsonl/events.jsonl) para o Athena poder criar uma tabela por pasta.
    p.add_argument("--events_path", default=None)
    p.add_argument("--products_path", default=None)
    p.add_argument("--reviews_path", default=None)
    p.add_argument("--output_path", required=True)
    p.add_argument("--master", default=None, help="ex.: local[2] (só localmente)")
    # O Glue injeta argumentos próprios (--JOB_NAME, --job-bookmark-option, ...).
    args, _unknown = p.parse_known_args(argv)
    args.events_path = args.events_path or join_path(args.raw_path, "events.jsonl")
    args.products_path = args.products_path or join_path(args.raw_path, "products.json")
    args.reviews_path = args.reviews_path or join_path(args.raw_path, "reviews.jsonl")
    return args


def join_path(base: str, *parts: str) -> str:
    return "/".join([base.rstrip("/")] + [p.strip("/") for p in parts])


def string_schema(cols) -> StructType:
    """Lê tudo como texto: um valor de tipo errado vira rejeição explícita, não null silencioso."""
    return StructType([StructField(c, StringType()) for c in cols] +
                      [StructField("_corrupt_record", StringType())])


def read_raw_json(spark, path: str, cols, multiline: bool = False) -> DataFrame:
    df = (spark.read.schema(string_schema(cols))
          .option("mode", "PERMISSIVE")
          .option("columnNameOfCorruptRecord", "_corrupt_record")
          .option("multiLine", str(multiline).lower())
          .json(path))
    # Guarda o registro original (para auditoria na quarentena).
    original = F.coalesce(F.col("_corrupt_record"), F.to_json(F.struct(*[F.col(c) for c in cols])))
    # _ordem = posição de chegada (determinística para a mesma entrada): desempate da deduplicação.
    return (df.withColumn("registro_original", original)
              .withColumn("_ordem", F.monotonically_increasing_id())
              .cache())


def blank_to_null(df: DataFrame, cols) -> DataFrame:
    for c in cols:
        df = df.withColumn(c, F.when(F.trim(F.col(c)) == "", None).otherwise(F.col(c)))
    return df


def apply_rules(df: DataFrame, rules) -> DataFrame:
    """Avalia todas as regras e junta os motivos de falha em ``motivo`` (null = válido)."""
    reasons = [F.when(cond, F.lit(name)) for name, cond in rules]
    return df.withColumn("motivo", F.concat_ws(";", *reasons)) \
             .withColumn("motivo", F.when(F.col("motivo") == "", None).otherwise(F.col("motivo")))


def dedup(df: DataFrame, key: str, order_cols) -> DataFrame:
    """Marca como duplicado todo registro válido além do primeiro de cada chave."""
    w = Window.partitionBy(key).orderBy(*order_cols)
    df = df.withColumn("_rn", F.row_number().over(w))
    return df.withColumn(
        "motivo",
        F.when(F.col("motivo").isNull() & (F.col("_rn") > 1), F.lit(f"duplicado:{key}"))
        .otherwise(F.col("motivo")),
    ).drop("_rn")


def split_valid(df: DataFrame, typed_cols, table: str, ingest_ts):
    valid = df.filter(F.col("motivo").isNull()).select(*typed_cols)
    rejected = (df.filter(F.col("motivo").isNotNull())
                .select(F.lit(table).alias("tabela"), "motivo", "registro_original")
                .withColumn("data_ingestao", F.lit(ingest_ts)))
    return valid, rejected


def nonnull_but_invalid(raw_col: str, typed):
    return F.col(raw_col).isNotNull() & typed.isNull()


# ---------------------------------------------------------------------------
# Silver
# ---------------------------------------------------------------------------
def silver_events(spark, path, ingest_ts, product_ids: DataFrame):
    df = blank_to_null(read_raw_json(spark, path, EVENTS_COLS),
                       EVENTS_COLS)
    df = (df.withColumn("user_id_t", F.col("user_id").cast("long"))
            .withColumn("product_id_t", F.col("product_id").cast("long"))
            .withColumn("price_t", F.col("price").cast("decimal(12,2)"))
            .withColumn("ts_t", F.col("ts").cast("long"))
            .withColumn("event_type_t", F.lower(F.trim(F.col("event_type")))))

    rules = [("json_invalido", F.col("_corrupt_record").isNotNull())]
    rules += [(f"nulo:{c}", F.col("_corrupt_record").isNull() & F.col(c).isNull()) for c in EVENTS_COLS]
    rules += [
        ("tipo_invalido:user_id", nonnull_but_invalid("user_id", F.col("user_id_t"))),
        ("tipo_invalido:product_id", nonnull_but_invalid("product_id", F.col("product_id_t"))),
        ("tipo_invalido:price", nonnull_but_invalid("price", F.col("price_t"))),
        ("tipo_invalido:ts", nonnull_but_invalid("ts", F.col("ts_t"))),
        ("event_type_fora_do_dominio",
         F.col("event_type").isNotNull() & ~F.col("event_type_t").isin(EVENT_TYPES)),
        ("preco_invalido",
         F.col("price_t").isNotNull() & ((F.col("price_t") <= 0) | (F.col("price_t") > MAX_PRICE))),
        ("ts_invalido", F.col("ts_t").isNotNull() & (F.col("ts_t") <= 0)),
    ]
    df = apply_rules(df, rules)

    # Integridade referencial: produto precisa existir no catálogo válido.
    known = product_ids.select(F.col("product_id").alias("_pid"), F.lit(True).alias("_known"))
    df = df.join(F.broadcast(known), df.product_id_t == known._pid, "left")
    df = df.withColumn(
        "motivo",
        F.when(F.col("motivo").isNull() & F.col("_known").isNull(), F.lit("produto_inexistente"))
        .otherwise(F.col("motivo")),
    )
    df = dedup(df, "event_id", [F.col("ts_t").asc_nulls_last(), F.col("_ordem")])

    typed = [
        F.col("event_id"),
        F.col("user_id_t").alias("user_id"),
        F.col("product_id_t").alias("product_id"),
        F.col("event_type_t").alias("event_type"),
        F.col("price_t").alias("price"),
        F.col("ts_t").alias("ts"),
        F.to_timestamp(F.from_unixtime(F.col("ts_t"))).alias("event_ts"),
        F.to_date(F.from_unixtime(F.col("ts_t"))).alias("event_date"),
    ]
    return split_valid(df, typed, "events", ingest_ts)


def silver_products(spark, path, ingest_ts):
    df = blank_to_null(
        read_raw_json(spark, path, PRODUCTS_COLS, multiline=True),
        PRODUCTS_COLS)
    df = (df.withColumn("product_id_t", F.col("product_id").cast("long"))
            .withColumn("price_t", F.col("price").cast("decimal(12,2)"))
            .withColumn("category_t", F.lower(F.trim(F.col("category")))))
    rules = [("json_invalido", F.col("_corrupt_record").isNotNull())]
    rules += [(f"nulo:{c}", F.col("_corrupt_record").isNull() & F.col(c).isNull())
              for c in ("product_id", "category", "price")]
    rules += [
        ("tipo_invalido:product_id", nonnull_but_invalid("product_id", F.col("product_id_t"))),
        ("tipo_invalido:price", nonnull_but_invalid("price", F.col("price_t"))),
        ("preco_invalido",
         F.col("price_t").isNotNull() & ((F.col("price_t") <= 0) | (F.col("price_t") > MAX_PRICE))),
    ]
    df = dedup(apply_rules(df, rules), "product_id_t", [F.col("_ordem")])
    typed = [
        F.col("product_id_t").alias("product_id"),
        F.col("category_t").alias("category"),
        F.col("brand"),
        F.col("price_t").alias("price"),
        F.col("title"),
    ]
    return split_valid(df, typed, "products", ingest_ts)


def silver_reviews(spark, path, ingest_ts):
    df = blank_to_null(read_raw_json(spark, path, REVIEWS_COLS),
                       REVIEWS_COLS)
    df = (df.withColumn("product_id_t", F.col("product_id").cast("long"))
            .withColumn("rating_t", F.col("rating").cast("int")))
    rules = [("json_invalido", F.col("_corrupt_record").isNotNull())]
    rules += [(f"nulo:{c}", F.col("_corrupt_record").isNull() & F.col(c).isNull()) for c in REVIEWS_COLS]
    rules += [
        ("tipo_invalido:product_id", nonnull_but_invalid("product_id", F.col("product_id_t"))),
        ("tipo_invalido:rating", nonnull_but_invalid("rating", F.col("rating_t"))),
        ("rating_fora_da_faixa",
         F.col("rating_t").isNotNull() & ~F.col("rating_t").between(1, 5)),
    ]
    df = dedup(apply_rules(df, rules), "review_id", [F.col("_ordem")])
    typed = [
        F.col("review_id"),
        F.col("product_id_t").alias("product_id"),
        F.col("rating_t").alias("rating"),
        F.col("text"),
    ]
    return split_valid(df, typed, "reviews", ingest_ts)


# ---------------------------------------------------------------------------
# Gold
# ---------------------------------------------------------------------------
def gold_tables(events: DataFrame, products: DataFrame) -> dict[str, DataFrame]:
    joined = events.join(products.select("product_id", "category"), "product_id", "inner")
    purchases = joined.filter(F.col("event_type") == "purchase")

    # 1) Mesma regra do estágio sql: soma de events.price das compras, por categoria.
    receita = (purchases.groupBy("category")
               .agg(F.sum("price").cast("decimal(18,2)").alias("revenue"),
                    F.count(F.lit(1)).alias("purchases"),
                    F.countDistinct("user_id").alias("buyers"))
               .orderBy("category"))

    # 2) Funil de conversão por categoria.
    funil = (joined.groupBy("category")
             .agg(F.sum(F.when(F.col("event_type") == "view", 1).otherwise(0)).alias("views"),
                  F.sum(F.when(F.col("event_type") == "add_to_cart", 1).otherwise(0)).alias("add_to_cart"),
                  F.sum(F.when(F.col("event_type") == "purchase", 1).otherwise(0)).alias("purchases"))
             .withColumn("taxa_carrinho_por_view",
                         F.round(F.col("add_to_cart") / F.col("views"), 4))
             .withColumn("taxa_compra_por_view",
                         F.round(F.col("purchases") / F.col("views"), 4))
             .orderBy("category"))

    # 3) Receita mensal por categoria (série temporal para o dashboard).
    mensal = (purchases
              .withColumn("year", F.year("event_date"))
              .withColumn("month", F.month("event_date"))
              .groupBy("year", "month", "category")
              .agg(F.sum("price").cast("decimal(18,2)").alias("revenue"),
                   F.count(F.lit(1)).alias("purchases"))
              .orderBy("year", "month", "category"))
    return {"receita_por_categoria": receita, "funil_por_categoria": funil, "receita_mensal": mensal}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def _local_hostname_fix():
    """Execução local em container sem rede: evita esperas de DNS da JVM (sem efeito na AWS)."""
    import os
    import socket
    import tempfile
    os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")
    os.environ.setdefault("SPARK_LOCAL_HOSTNAME", "localhost")
    host = socket.gethostname()
    try:
        socket.gethostbyname(host)
    except OSError:
        path = os.path.join(tempfile.gettempdir(), "mercadofacil_jvm_hosts")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(f"127.0.0.1 localhost {host}\n::1 localhost\n")
        os.environ["JDK_JAVA_OPTIONS"] = (os.environ.get("JDK_JAVA_OPTIONS", "") +
                                          f" -Djdk.net.hosts.file={path}").strip()


def build_spark(master):
    b = SparkSession.builder.appName("mercadofacil-etl")
    if master:
        _local_hostname_fix()
        b = (b.master(master)
             .config("spark.ui.enabled", "false")
             .config("spark.ui.showConsoleProgress", "false")
             .config("spark.driver.host", "127.0.0.1")
             .config("spark.sql.shuffle.partitions", "8"))
    b = b.config("spark.sql.session.timeZone", "UTC") \
         .config("spark.sql.sources.partitionOverwriteMode", "static")
    return b.getOrCreate()


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    spark = build_spark(args.master)
    spark.sparkContext.setLogLevel("WARN")
    t0 = time.time()
    ingest_ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    out = args.output_path

    products, q_products = silver_products(spark, args.products_path, ingest_ts)
    products = products.cache()
    events, q_events = silver_events(spark, args.events_path, ingest_ts, products)
    reviews, q_reviews = silver_reviews(spark, args.reviews_path, ingest_ts)

    events.repartition("event_type").write.mode("overwrite") \
        .partitionBy("event_type").parquet(join_path(out, "silver", "events"))
    products.coalesce(1).write.mode("overwrite").parquet(join_path(out, "silver", "products"))
    reviews.write.mode("overwrite").parquet(join_path(out, "silver", "reviews"))

    # Contagem feita no DataFrame (não relendo o Parquet): com dado limpo a quarentena
    # é vazia, o Spark grava só _SUCCESS e não há schema para reler.
    quarantine = q_events.unionByName(q_products).unionByName(q_reviews).cache()
    q_counts = {r["tabela"] + ":" + r["motivo"]: r["count"]
                for r in quarantine.groupBy("tabela", "motivo").count().collect()}
    quarantine.coalesce(1).write.mode("overwrite").partitionBy("tabela") \
        .parquet(join_path(out, "quarentena"))

    # A gold lê a silver já gravada: garante que só dado validado chega ao negócio.
    s_events = spark.read.parquet(join_path(out, "silver", "events"))
    s_products = spark.read.parquet(join_path(out, "silver", "products"))
    for name, df in gold_tables(s_events, s_products).items():
        writer = df.coalesce(1).write.mode("overwrite")
        if name == "receita_mensal":
            writer = writer.partitionBy("year")
        writer.parquet(join_path(out, "gold", name))

    metrics = {
        "silver_events": s_events.count(),
        "silver_products": s_products.count(),
        "silver_reviews": spark.read.parquet(join_path(out, "silver", "reviews")).count(),
        "quarentena_total": sum(q_counts.values()),
        "quarentena": q_counts,
        "segundos": round(time.time() - t0, 1),
        "inicio_utc": ingest_ts,
    }
    payload = json.dumps(metrics, ensure_ascii=False, sort_keys=True)
    print("[etl] métricas: " + payload)
    # Também grava as métricas no lake (auditoria da execução, fica ao lado das camadas).
    spark.createDataFrame([(payload,)], "value string").coalesce(1) \
        .write.mode("overwrite").text(join_path(out, "metricas"))
    spark.stop()
    return metrics


if __name__ == "__main__":
    main()
