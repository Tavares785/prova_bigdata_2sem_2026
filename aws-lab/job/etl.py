"""Job Glue/Spark das camadas raw, silver, quarentena e gold."""

from __future__ import annotations

import argparse
import sys

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import (
    DoubleType,
    IntegerType,
    LongType,
    StringType,
    StructField,
    StructType,
)

EVENTS_SCHEMA = StructType(
    [
        StructField("event_id", StringType(), True),
        StructField("user_id", LongType(), True),
        StructField("product_id", LongType(), True),
        StructField("event_type", StringType(), True),
        StructField("price", DoubleType(), True),
        StructField("ts", LongType(), True),
    ]
)
PRODUCTS_SCHEMA = StructType(
    [
        StructField("product_id", LongType(), True),
        StructField("category", StringType(), True),
        StructField("brand", StringType(), True),
        StructField("price", DoubleType(), True),
        StructField("title", StringType(), True),
    ]
)
REVIEWS_SCHEMA = StructType(
    [
        StructField("review_id", StringType(), True),
        StructField("product_id", LongType(), True),
        StructField("rating", IntegerType(), True),
        StructField("text", StringType(), True),
    ]
)
EVENT_TYPES = ("view", "add_to_cart", "purchase")


def _reasoned(
    frame: DataFrame,
    columns: tuple[str, ...],
    required: tuple[str, ...],
    dataset: str,
    duplicate_key: str | None = None,
) -> tuple[DataFrame, DataFrame]:
    """Separa registros válidos e rejeitados com os motivos de validação."""
    data = frame
    if duplicate_key:
        counts = data.groupBy(duplicate_key).count().withColumnRenamed(
            "count", "_key_count"
        )
        data = data.join(counts, on=duplicate_key, how="left")
    checks = [
        F.when(F.col(column).isNull(), F.lit(f"nulo:{column}"))
        for column in required
    ]
    if duplicate_key:
        checks.append(
            F.when(F.col("_key_count") > 1, F.lit(f"duplicado:{duplicate_key}"))
        )
    if dataset == "events":
        checks.append(
            F.when(
                ~F.col("event_type").isin(*EVENT_TYPES),
                F.lit("event_type_fora_do_dominio"),
            )
        )
        checks.append(
            F.when(
                F.col("price").isNull()
                | F.isnan(F.col("price"))
                | (F.abs(F.col("price")) == F.lit(float("inf")))
                | (F.col("price") <= 0),
                F.lit("preco_invalido"),
            )
        )
    elif "price" in columns:
        checks.append(
            F.when(
                F.col("price").isNull()
                | F.isnan(F.col("price"))
                | (F.abs(F.col("price")) == F.lit(float("inf")))
                | (F.col("price") <= 0),
                F.lit("preco_invalido"),
            )
        )
    if dataset == "reviews":
        checks.append(
            F.when(
                (F.col("rating") < 1) | (F.col("rating") > 5),
                F.lit("rating_fora_do_dominio"),
            )
        )
    if dataset == "features":
        checks.extend(
            [
                F.when(
                    F.isnan(F.col("price_ratio"))
                    | (F.abs(F.col("price_ratio")) == F.lit(float("inf")))
                    | (F.col("price_ratio") < 0),
                    F.lit("price_ratio_invalido"),
                ),
                F.when(
                    ~F.col("event_type_idx").isin(0, 1, 2),
                    F.lit("event_type_idx_fora_do_dominio"),
                ),
                F.when(
                    (F.col("user_bucket") < 0) | (F.col("user_bucket") > 9),
                    F.lit("user_bucket_fora_do_dominio"),
                ),
                F.when(
                    ~F.col("converteu").isin(0, 1),
                    F.lit("converteu_fora_do_dominio"),
                ),
            ]
        )

    reasoned = data.withColumn("_reason", F.concat_ws("; ", *checks))
    invalid = reasoned.where(F.col("_reason") != "").select(
        F.lit(dataset).alias("dataset"),
        F.col("_reason").alias("motivo"),
        F.to_json(F.struct(*[F.col(column) for column in columns])).alias("registro"),
    )
    valid = reasoned.where(F.col("_reason") == "").select(*columns)
    return valid, invalid


def run_job(spark: SparkSession, input_path: str, output_path: str) -> dict[str, int]:
    """Executa validação silver e agregações gold em disco ou no S3."""
    base = input_path.rstrip("/")
    events_path = f"{base}/events.jsonl"
    products_path = f"{base}/products.json"
    reviews_path = f"{base}/reviews.jsonl"
    features_path = f"{base}/features.parquet"

    events_raw = spark.read.schema(EVENTS_SCHEMA).json(events_path)
    products_raw = (
        spark.read.option("multiLine", "true").schema(PRODUCTS_SCHEMA).json(products_path)
    )
    reviews_raw = spark.read.schema(REVIEWS_SCHEMA).json(reviews_path)

    events, events_rejected = _reasoned(
        events_raw,
        ("event_id", "user_id", "product_id", "event_type", "price", "ts"),
        ("event_id", "user_id", "product_id", "event_type", "price", "ts"),
        "events",
        duplicate_key="event_id",
    )
    products, products_rejected = _reasoned(
        products_raw,
        ("product_id", "category", "brand", "price", "title"),
        ("product_id", "category", "brand", "price", "title"),
        "products",
        duplicate_key="product_id",
    )
    reviews, reviews_rejected = _reasoned(
        reviews_raw,
        ("review_id", "product_id", "rating", "text"),
        ("review_id", "product_id", "rating", "text"),
        "reviews",
        duplicate_key="review_id",
    )

    silver_root = f"{output_path.rstrip('/')}/silver"
    events.write.mode("overwrite").parquet(f"{silver_root}/events")
    products.write.mode("overwrite").parquet(f"{silver_root}/products")
    reviews.write.mode("overwrite").parquet(f"{silver_root}/reviews")

    feature_columns = (
        "event_id",
        "price",
        "price_ratio",
        "event_type_idx",
        "user_bucket",
        "converteu",
    )
    features_raw = spark.read.parquet(features_path)
    typed_features = features_raw.select(
        F.col("event_id").cast(StringType()).alias("event_id"),
        F.col("price").cast(DoubleType()).alias("price"),
        F.col("price_ratio").cast(DoubleType()).alias("price_ratio"),
        F.col("event_type_idx").cast(IntegerType()).alias("event_type_idx"),
        F.col("user_bucket").cast(IntegerType()).alias("user_bucket"),
        F.col("converteu").cast(IntegerType()).alias("converteu"),
    )
    features, features_rejected = _reasoned(
        typed_features,
        feature_columns,
        feature_columns,
        "features",
        duplicate_key="event_id",
    )
    features.write.mode("overwrite").parquet(f"{silver_root}/features")
    rejects = (
        events_rejected.unionByName(products_rejected)
        .unionByName(reviews_rejected)
        .unionByName(features_rejected)
    )
    rejects.write.mode("overwrite").parquet(
        f"{output_path.rstrip('/')}/quarentena/registros"
    )

    gold_root = f"{output_path.rstrip('/')}/gold"
    joined = events.alias("e").join(
        products.select("product_id", "category").alias("p"),
        on="product_id",
        how="inner",
    )
    revenue = (
        joined.where(F.col("event_type") == "purchase")
        .groupBy("category")
        .agg(F.round(F.sum("price"), 2).alias("revenue"))
        .orderBy("category")
    )
    revenue.write.mode("overwrite").parquet(f"{gold_root}/revenue_by_category")
    funnel = (
        joined.groupBy("category")
        .agg(
            F.count("*").alias("event_count"),
            F.sum(F.when(F.col("event_type") == "purchase", 1).otherwise(0)).alias(
                "purchase_count"
            ),
            F.round(
                F.sum(
                    F.when(F.col("event_type") == "purchase", F.col("price")).otherwise(
                        0.0
                    )
                ),
                2,
            ).alias("purchase_revenue"),
        )
        .orderBy("category")
    )
    funnel.write.mode("overwrite").parquet(f"{gold_root}/category_funnel")
    purchase_detail = (
        joined.where(F.col("event_type") == "purchase")
        .withColumn("event_date", F.to_date(F.from_unixtime("ts")))
        .withColumn("month", F.date_format("event_date", "yyyy-MM"))
        .select(
            "event_id",
            "user_id",
            "product_id",
            "category",
            "event_date",
            "month",
            F.col("price").alias("revenue"),
        )
    )
    purchase_detail.write.mode("overwrite").parquet(
        f"{gold_root}/purchases_unpartitioned"
    )
    purchase_detail.write.mode("overwrite").partitionBy("month").parquet(
        f"{gold_root}/purchases_by_month"
    )

    return {
        "events_validos": events.count(),
        "produtos_validos": products.count(),
        "reviews_validas": reviews.count(),
        "registros_rejeitados": rejects.count(),
        "features_processadas": features.count(),
    }


def _run_local(input_path: str, output_path: str) -> None:
    spark = (
        SparkSession.builder.appName("mercadofacil-etl-local")
        .master("local[*]")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "4")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    try:
        summary = run_job(spark, input_path, output_path)
        print(f"ETL local concluído: {summary}")
    finally:
        spark.stop()


def _run_glue() -> None:
    from awsglue.context import GlueContext
    from awsglue.job import Job
    from awsglue.utils import getResolvedOptions
    from pyspark.context import SparkContext

    args = getResolvedOptions(
        sys.argv, ["JOB_NAME", "INPUT_PATH", "OUTPUT_PATH"]
    )
    context = GlueContext(SparkContext.getOrCreate())
    job = Job(context)
    job.init(args["JOB_NAME"], args)
    summary = run_job(
        context.spark_session, args["INPUT_PATH"], args["OUTPUT_PATH"]
    )
    print(f"ETL Glue concluído: {summary}")
    job.commit()


def main(argv: list[str] | None = None) -> int:
    if "--JOB_NAME" in sys.argv:
        _run_glue()
        return 0
    parser = argparse.ArgumentParser(description="ETL local/Glue da MercadoFacil.")
    parser.add_argument("--input", help="diretório raw local ou URI S3")
    parser.add_argument("--output", help="diretório raiz de silver/gold")
    args = parser.parse_args(argv)
    if not args.input or not args.output:
        parser.error("--input e --output são obrigatórios no modo local")
    _run_local(args.input, args.output)
    return 0


if __name__ == "__main__":
    main()
