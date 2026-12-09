import argparse
import csv
import json
import os

POSITIVE = set(
    "excelente adorei recomendo otima rapida satisfeito perfeito "
    "funcionou bem gostei muito bastante super qualidade".split()
)
NEGATIVE = set(
    "pessimo quebrou nao ruim defeito horrivel decepcionado fraco perda".split()
)


def classify(tokens):
    pos = sum(1 for t in tokens if t in POSITIVE)
    neg = sum(1 for t in tokens if t in NEGATIVE)
    if pos > neg:
        return "pos"
    if neg > pos:
        return "neg"
    return "neu"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    path = args.input
    if os.path.isdir(path):
        path = os.path.join(path, "reviews.jsonl")

    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            tokens = str(rec["text"]).split()
            rows.append((rec["review_id"], len(tokens), classify(tokens)))

    rows.sort(key=lambda r: r[0])

    with open(args.output, "w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out)
        writer.writerow(["review_id", "tokens", "sentiment"])
        writer.writerows(rows)


if __name__ == "__main__":
    main()
