import argparse
import csv
import json

from pyspark import SparkConf, SparkContext


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    conf = SparkConf().setMaster("local[*]").setAppName("revenue_by_user")
    sc = SparkContext.getOrCreate(conf)
    sc.setLogLevel("ERROR")

    try:
        events = sc.textFile(args.input)

        revenue_by_user = (
            events
            .map(json.loads)
            .filter(lambda event: event["event_type"] == "purchase")
            .map(lambda event: (int(event["user_id"]), float(event["price"])))
            .reduceByKey(lambda total, price: total + price)
            .sortByKey()
            .collect()
        )

        with open(args.output, "w", newline="", encoding="utf-8") as output:
            writer = csv.writer(output)
            writer.writerow(["user_id", "revenue"])

            for user_id, revenue in revenue_by_user:
                writer.writerow([user_id, f"{revenue:.2f}"])
    finally:
        sc.stop()


if __name__ == "__main__":
    main()
