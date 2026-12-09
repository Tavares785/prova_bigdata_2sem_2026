"""Implementações dos estágios avaliados pela interface run.sh."""

from __future__ import annotations

import csv
import json
import operator
import tempfile
import uuid
from collections import Counter, OrderedDict, defaultdict
from pathlib import Path
from typing import Any

from .io_utils import read_jsonl, write_csv, write_json


POSITIVE_WORDS = {
    "excelente",
    "adorei",
    "recomendo",
    "otima",
    "rapida",
    "satisfeito",
    "perfeito",
    "funcionou",
    "bem",
    "gostei",
    "muito",
    "bastante",
    "super",
    "qualidade",
}
NEGATIVE_WORDS = {
    "pessimo",
    "quebrou",
    "nao",
    "ruim",
    "defeito",
    "horrivel",
    "decepcionado",
    "fraco",
    "perda",
}
PRODUCT_FIELDS = ("product_id", "category", "brand", "price", "title")


def _require_file(path: str | Path) -> Path:
    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(f"Arquivo de entrada não encontrado: {file_path}")
    return file_path


def _require_directory(path: str | Path) -> Path:
    directory = Path(path)
    if not directory.is_dir():
        raise FileNotFoundError(f"Diretório de entrada não encontrado: {directory}")
    return directory


def _spark_session(app_name: str):
    from pyspark.sql import SparkSession

    spark = (
        SparkSession.builder.appName(app_name)
        .master("local[*]")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "4")
        .config("spark.sql.streaming.forceDeleteTempCheckpointLocation", "true")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def run_wordcount(input_path: str | Path, output_path: str | Path) -> None:
    """Executa map, reduce e ordenação distribuídos sobre os títulos."""
    source = _require_file(input_path)
    spark = _spark_session("mercadofacil-wordcount")
    try:
        counts = (
            spark.sparkContext.textFile(str(source))
            .flatMap(lambda line: line.split())
            .map(lambda word: (word, 1))
            .reduceByKey(operator.add)
            .collect()
        )
    finally:
        spark.stop()
    rows = sorted(counts, key=lambda item: (-item[1], item[0]))
    write_csv(output_path, ("word", "count"), rows)


def run_stream(input_path: str | Path, output_path: str | Path) -> None:
    """Consome JSONL como fluxo estruturado e agrega todos os micro-lotes."""
    source = _require_file(input_path)
    from pyspark.sql import functions as F
    from pyspark.sql.types import StringType, StructField, StructType

    schema = StructType([StructField("event_type", StringType(), True)])
    query_name = f"event_counts_{uuid.uuid4().hex}"
    spark = _spark_session("mercadofacil-stream")
    try:
        events = (
            spark.readStream.format("text")
            .option("pathGlobFilter", source.name)
            .load(str(source.parent.resolve()))
            .where(F.input_file_name() == source.resolve().as_uri())
            .select(F.from_json(F.col("value"), schema).alias("event"))
            .select(F.col("event.event_type").alias("event_type"))
        )
        with tempfile.TemporaryDirectory(prefix="mercadofacil-stream-") as checkpoint:
            query = (
                events.groupBy("event_type")
                .count()
                .writeStream.format("memory")
                .queryName(query_name)
                .outputMode("complete")
                .option("checkpointLocation", checkpoint)
                .trigger(availableNow=True)
                .start()
            )
            query.awaitTermination()
            counts = spark.sql(
                f"SELECT event_type, count FROM {query_name} ORDER BY event_type"
            ).collect()
    finally:
        spark.stop()
    write_csv(
        output_path,
        ("event_type", "count"),
        ((row["event_type"], row["count"]) for row in counts),
    )


def parse_catalog(source: str | Path | list[dict[str, Any]]) -> list[OrderedDict]:
    """Normaliza produtos e preserva a ordem de campos do contrato."""
    if isinstance(source, list):
        products = source
    elif isinstance(source, Path):
        with Path(source).open(encoding="utf-8") as input_file:
            products = json.load(input_file)
    elif isinstance(source, str) and source.lstrip().startswith("["):
        products = json.loads(source)
    elif isinstance(source, str) and Path(source).is_file():
        with Path(source).open(encoding="utf-8") as input_file:
            products = json.load(input_file)
    else:
        products = json.loads(str(source))
    if not isinstance(products, list):
        raise ValueError("O catálogo precisa ser um array JSON.")

    normalized: list[OrderedDict] = []
    for index, product in enumerate(products):
        if not isinstance(product, dict):
            raise ValueError(f"O produto na posição {index} não é um objeto.")
        try:
            item = OrderedDict(
                (
                    ("product_id", int(product["product_id"])),
                    ("category", str(product["category"])),
                    ("brand", str(product["brand"])),
                    ("price", float(product["price"])),
                    ("title", str(product["title"])),
                )
            )
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(f"Produto inválido na posição {index}: {error}") from error
        normalized.append(item)
    return normalized


def print_catalog(catalog: list[OrderedDict]) -> str:
    """Serializa catálogo normalizado sem alterar ordem de campos ou registros."""
    return json.dumps(catalog, ensure_ascii=False, separators=(",", ":"))


def run_nosql(input_path: str | Path, output_path: str | Path) -> None:
    """Modela produtos em documentos por categoria e agrega quantidades."""
    source = _require_file(input_path)
    catalog = parse_catalog(source)
    documents_by_category: dict[str, list[OrderedDict]] = defaultdict(list)
    for product in catalog:
        documents_by_category[product["category"]].append(product)
    result = {
        category: len(documents)
        for category, documents in sorted(documents_by_category.items())
    }
    write_json(output_path, result)


def run_rdd(input_path: str | Path, output_path: str | Path) -> None:
    """Soma compras por usuário com a API básica de RDD do Spark."""
    source = _require_file(input_path)
    spark = _spark_session("mercadofacil-rdd")
    try:
        revenues = (
            spark.sparkContext.textFile(str(source))
            .map(json.loads)
            .filter(lambda event: event["event_type"] == "purchase")
            .map(lambda event: (int(event["user_id"]), float(event["price"])))
            .reduceByKey(operator.add)
            .sortByKey(ascending=True)
            .collect()
        )
    finally:
        spark.stop()
    write_csv(
        output_path,
        ("user_id", "revenue"),
        ((user_id, f"{revenue:.2f}") for user_id, revenue in revenues),
    )


def run_sql(input_path: str | Path, output_path: str | Path) -> None:
    """Junta Parquet e agrega receita com a API estruturada e Spark SQL."""
    source = _require_directory(input_path)
    events_path = source / "events.parquet"
    products_path = source / "products.parquet"
    if not events_path.exists():
        raise FileNotFoundError(f"Arquivo Parquet ausente: {events_path}")
    if not products_path.exists():
        raise FileNotFoundError(f"Arquivo Parquet ausente: {products_path}")

    spark = _spark_session("mercadofacil-sql")
    try:
        spark.read.parquet(str(events_path)).createOrReplaceTempView("events")
        spark.read.parquet(str(products_path)).createOrReplaceTempView("products")
        results = spark.sql(
            """
            SELECT p.category AS category, SUM(e.price) AS revenue
            FROM events e
            INNER JOIN products p ON e.product_id = p.product_id
            WHERE e.event_type = 'purchase'
            GROUP BY p.category
            ORDER BY p.category ASC
            """
        ).collect()
    finally:
        spark.stop()
    write_csv(
        output_path,
        ("category", "revenue"),
        ((row["category"], f"{float(row['revenue']):.2f}") for row in results),
    )


def run_ml(input_path: str | Path, output_path: str | Path) -> None:
    """Treina a árvore determinística e grava a acurácia especificada."""
    source = _require_file(input_path)
    import pandas as pd
    from sklearn.metrics import accuracy_score
    from sklearn.model_selection import train_test_split
    from sklearn.tree import DecisionTreeClassifier

    frame = pd.read_parquet(source)
    features = frame[["price", "price_ratio", "user_bucket"]]
    labels = frame["converteu"]
    x_train, x_test, y_train, y_test = train_test_split(
        features, labels, test_size=0.3, random_state=42, shuffle=True
    )
    model = DecisionTreeClassifier(random_state=42)
    model.fit(x_train, y_train)
    accuracy = round(float(accuracy_score(y_test, model.predict(x_test))), 4)
    write_json(output_path, {"accuracy": accuracy})


def run_nlp(input_path: str | Path, output_path: str | Path) -> None:
    """Conta tokens e aplica léxico fixo sem normalizações implícitas."""
    source = _require_file(input_path)
    reviews = read_jsonl(source)
    rows = []
    for review in reviews:
        tokens = review["text"].split()
        positive = sum(token in POSITIVE_WORDS for token in tokens)
        negative = sum(token in NEGATIVE_WORDS for token in tokens)
        if positive > negative:
            sentiment = "pos"
        elif negative > positive:
            sentiment = "neg"
        else:
            sentiment = "neu"
        rows.append((review["review_id"], len(tokens), sentiment))
    rows.sort(key=lambda row: row[0])
    write_csv(output_path, ("review_id", "tokens", "sentiment"), rows)


def _read_revenue_csv(input_path: str | Path) -> list[tuple[str, float]]:
    source = _require_file(input_path)
    with source.open(encoding="utf-8", newline="") as input_file:
        reader = csv.DictReader(input_file)
        required = {"category", "revenue"}
        if reader.fieldnames is None or not required.issubset(reader.fieldnames):
            raise ValueError("O CSV precisa conter as colunas category e revenue.")
        return [
            (row["category"], float(row["revenue"]))
            for row in reader
        ]


def run_dw(input_path: str | Path, output_path: str | Path) -> None:
    """Seleciona e classifica as cinco maiores receitas."""
    revenues = _read_revenue_csv(input_path)
    ranked = sorted(revenues, key=lambda row: (-row[1], row[0]))[:5]
    write_csv(
        output_path,
        ("category", "revenue", "rank"),
        (
            (category, f"{revenue:.2f}", rank)
            for rank, (category, revenue) in enumerate(ranked, start=1)
        ),
    )


def run_viz(input_path: str | Path, output_path: str | Path) -> None:
    """Calcula participação das categorias no total recebido como entrada."""
    source = _require_file(input_path)
    with source.open(encoding="utf-8", newline="") as input_file:
        reader = csv.DictReader(input_file)
        required = {"category", "revenue", "rank"}
        if reader.fieldnames is None or not required.issubset(reader.fieldnames):
            raise ValueError("O CSV precisa conter category, revenue e rank.")
        records = [
            {
                "category": row["category"],
                "revenue": float(row["revenue"]),
                "rank": int(row["rank"]),
            }
            for row in reader
        ]
    total = sum(record["revenue"] for record in records)
    records.sort(key=lambda record: record["rank"])
    write_csv(
        output_path,
        ("category", "revenue", "rank", "pct_share"),
        (
            (
                record["category"],
                f"{record['revenue']:.2f}",
                record["rank"],
                f"{(record['revenue'] / total * 100) if total else 0.0:.2f}",
            )
            for record in records
        ),
    )


def run_pipeline(input_path: str | Path, output_path: str | Path) -> None:
    """Encadeia os estágios e grava o resumo integrado com schema fixo."""
    source = _require_directory(input_path)
    required = (
        "events.jsonl",
        "events.parquet",
        "products.json",
        "products.parquet",
        "reviews.jsonl",
        "features.parquet",
    )
    for filename in required:
        _require_file(source / filename)

    with tempfile.TemporaryDirectory(prefix="mercadofacil-pipeline-") as temp_dir:
        work = Path(temp_dir)
        stream_path = work / "event_counts.csv"
        products_path = work / "catalog_query.json"
        users_path = work / "revenue_by_user.csv"
        revenue_path = work / "revenue_by_category.csv"
        ml_path = work / "ml_metrics.json"
        sentiment_path = work / "sentiment.csv"
        ranked_path = work / "top_categories.csv"
        viz_path = work / "dashboard_dataset.csv"

        run_stream(source / "events.jsonl", stream_path)
        run_nosql(source / "products.json", products_path)
        run_rdd(source / "events.jsonl", users_path)
        run_sql(source, revenue_path)
        run_ml(source / "features.parquet", ml_path)
        run_nlp(source / "reviews.jsonl", sentiment_path)
        run_dw(revenue_path, ranked_path)
        run_viz(ranked_path, viz_path)

        with stream_path.open(encoding="utf-8", newline="") as stream_file:
            event_counts = {
                row["event_type"]: int(row["count"])
                for row in csv.DictReader(stream_file)
            }
        with products_path.open(encoding="utf-8") as products_file:
            products_per_category = json.load(products_file)
        with users_path.open(encoding="utf-8", newline="") as users_file:
            users_with_revenue = sum(1 for _ in csv.DictReader(users_file))
        with ranked_path.open(encoding="utf-8", newline="") as ranked_file:
            ranked_categories = [
                row["category"]
                for row in sorted(
                    csv.DictReader(ranked_file), key=lambda row: int(row["rank"])
                )
            ]
        with ml_path.open(encoding="utf-8") as ml_file:
            ml_accuracy = json.load(ml_file)["accuracy"]
        sentiment_counts: Counter[str] = Counter()
        with sentiment_path.open(encoding="utf-8", newline="") as sentiment_file:
            for row in csv.DictReader(sentiment_file):
                sentiment_counts[row["sentiment"]] += 1

        summary = {
            "event_counts": event_counts,
            "products_por_categoria": products_per_category,
            "usuarios_com_receita": users_with_revenue,
            "categorias_ranqueadas": ranked_categories,
            "top_category": ranked_categories[0] if ranked_categories else None,
            "ml_accuracy": ml_accuracy,
            "sentiment_counts": {
                sentiment: sentiment_counts[sentiment]
                for sentiment in ("neg", "neu", "pos")
            },
        }
    write_json(output_path, summary)
