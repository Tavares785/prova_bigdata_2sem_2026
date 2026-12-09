"""Estágio ml — árvore de decisão para prever conversão (configuração fixada)."""
from __future__ import annotations

from pathlib import Path

from mercadofacil.io_utils import resolve_file, write_json

FEATURES = ["price", "price_ratio", "user_bucket"]  # event_type_idx fica de fora: vaza o rótulo
LABEL = "converteu"


def train_and_evaluate(src: Path) -> float:
    import pandas as pd
    from sklearn.metrics import accuracy_score
    from sklearn.model_selection import train_test_split
    from sklearn.tree import DecisionTreeClassifier

    df = pd.read_parquet(src)
    X = df[FEATURES]
    y = df[LABEL]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.3, random_state=42, shuffle=True
    )
    model = DecisionTreeClassifier(random_state=42)
    model.fit(X_train, y_train)
    return round(float(accuracy_score(y_test, model.predict(X_test))), 4)


def run(input_path: Path, output_path: Path) -> None:
    src = resolve_file(input_path, "features.parquet")
    write_json(output_path, {"accuracy": train_and_evaluate(src)})
