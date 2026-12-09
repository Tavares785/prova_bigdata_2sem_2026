import argparse
import csv
import json
from collections import Counter


def count_events(input_path):
    counts = Counter()

    with open(input_path, encoding="utf-8") as source:
        for line in source:
            event = json.loads(line)
            counts[event["event_type"]] += 1

    return counts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    counts = count_events(args.input)

    with open(args.output, "w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output)
        writer.writerow(["event_type", "count"])

        for event_type in sorted(counts):
            writer.writerow([event_type, counts[event_type]])


if __name__ == "__main__":
    main()
