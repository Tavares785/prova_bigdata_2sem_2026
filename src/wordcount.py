from collections import defaultdict
import argparse
import csv


def map_line(line):
    words = line.strip().split()
    mapped = []

    for word in words:
        mapped.append((word, 1))

    return mapped


def shuffle_pairs(pairs):
    groups = defaultdict(list)

    for word, value in pairs:
        groups[word].append(value)

    return groups


def reduce_pairs(groups):
    counts = {}

    for word, values in groups.items():
        counts[word] = sum(values)

    return counts


def count_file(input_path):
    pairs = []

    with open(input_path, encoding="utf-8") as source:
        for line in source:
            pairs.extend(map_line(line))

    groups = shuffle_pairs(pairs)
    return reduce_pairs(groups)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    counts = count_file(args.input)
    rows = sorted(counts.items(), key=lambda item: (-item[1], item[0]))

    with open(args.output, "w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output)
        writer.writerow(["word", "count"])
        writer.writerows(rows)


if __name__ == "__main__":
    main()
