import argparse
import csv
import os
from decimal import Decimal, InvalidOperation


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    input_path = args.input
    if os.path.isdir(input_path):
        input_path = os.path.join(input_path, "revenue_by_category.csv")

    rows = []
    with open(input_path, newline="", encoding="utf-8") as source:
        reader = csv.DictReader(source)

        if not reader.fieldnames or not {"category", "revenue"}.issubset(reader.fieldnames):
            raise ValueError("A entrada deve ter as colunas category,revenue")

        for row in reader:
            try:
                revenue = Decimal(row["revenue"]).quantize(Decimal("0.01"))
            except (InvalidOperation, TypeError):
                raise ValueError(f"Receita inválida para a categoria {row['category']!r}")

            rows.append((row["category"], revenue))

    rows.sort(key=lambda row: (-row[1], row[0]))
    top_rows = rows[:5]

    with open(args.output, "w", newline="", encoding="utf-8") as destination:
        writer = csv.writer(destination)
        writer.writerow(["category", "revenue", "rank"])

        for rank, (category, revenue) in enumerate(top_rows, start=1):
            writer.writerow([category, f"{revenue:.2f}", rank])


if __name__ == "__main__":
    main()
