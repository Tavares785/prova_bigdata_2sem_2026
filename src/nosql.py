import argparse
import json
from collections import defaultdict


CAMPOS = ("product_id", "category", "brand", "price", "title")


def parse_catalog(text):
    products = json.loads(text)
    catalog = []

    for product in products:
        catalog.append({
            "product_id": int(product["product_id"]),
            "category": product["category"],
            "brand": product["brand"],
            "price": float(product["price"]),
            "title": product["title"],
        })

    return catalog


def print_catalog(catalog):
    return json.dumps(catalog, ensure_ascii=False)


def count_by_category(catalog):
    counts = defaultdict(int)

    for product in catalog:
        counts[product["category"]] += 1

    return dict(sorted(counts.items()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    with open(args.input, encoding="utf-8") as source:
        catalog = parse_catalog(source.read())

    # Confere a propriedade exigida de round-trip.
    assert parse_catalog(print_catalog(catalog)) == catalog

    result = count_by_category(catalog)

    with open(args.output, "w", encoding="utf-8") as output:
        json.dump(result, output, ensure_ascii=False, sort_keys=True)
        output.write("\n")


if __name__ == "__main__":
    main()
