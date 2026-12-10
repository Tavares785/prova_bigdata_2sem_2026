import argparse
import json
import os

import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier

FEATURES = ["price", "price_ratio", "user_bucket"]
LABEL = "converteu"


def find_parquet(path):
    if os.path.isdir(path):
        return os.path.join(path, "features.parquet")
    return path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    df = pd.read_parquet(find_parquet(args.input))

    X = df[FEATURES]
    y = df[LABEL]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.3, random_state=42, shuffle=True
    )

    model = DecisionTreeClassifier(random_state=42)
    model.fit(X_train, y_train)

    accuracy = round(float(model.score(X_test, y_test)), 4)

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump({"accuracy": accuracy}, f)


if __name__ == "__main__":
    main()
