import argparse
import csv
import os

from pyspark.sql import SparkSession


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    spark = (
        SparkSession.builder
        .master("local[*]")
        .appName("revenue_by_category")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")

    try:
        events_path = os.path.join(args.input, "events.parquet")
        products_path = os.path.join(args.input, "products.parquet")

        events = spark.read.parquet(events_path)
        products = spark.read.parquet(products_path)

        events.createOrReplaceTempView("events")
        products.createOrReplaceTempView("products")

        result = spark.sql("""
            SELECT
                p.category AS category,
                ROUND(SUM(e.price), 2) AS revenue
            FROM events e
            JOIN products p
                ON e.product_id = p.product_id
            WHERE e.event_type = 'purchase'
            GROUP BY p.category
            ORDER BY category ASC
        """)

        rows = result.collect()

        with open(args.output, "w", newline="", encoding="utf-8") as output:
            writer = csv.writer(output)
            writer.writerow(["category", "revenue"])

            for row in rows:
                writer.writerow([row["category"], f'{float(row["revenue"]):.2f}'])
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
