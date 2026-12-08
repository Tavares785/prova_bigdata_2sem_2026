"""Estágio ``ml``: acurácia de uma árvore de decisão, na configuração exata do README.

Features (nesta ordem): ``price``, ``price_ratio``, ``user_bucket``. Rótulo: ``converteu``.
``event_type_idx`` fica de fora: ``converteu`` é definido a partir de ``event_type``
(``purchase``), então usá-la vazaria o rótulo.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from ..io_utils import escrever_json, resolver_entrada

ARQUIVO_ENTRADA = "features.parquet"
FEATURES = ["price", "price_ratio", "user_bucket"]
ROTULO = "converteu"


def calcular_acuracia(df) -> float:
    from sklearn.metrics import accuracy_score
    from sklearn.model_selection import train_test_split
    from sklearn.tree import DecisionTreeClassifier

    X = df[FEATURES]
    y = df[ROTULO]
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.3, random_state=42, shuffle=True)
    modelo = DecisionTreeClassifier(random_state=42).fit(X_tr, y_tr)
    return round(float(accuracy_score(y_te, modelo.predict(X_te))), 4)


def executar(entrada: Path, saida: Optional[Path], opcoes: dict) -> None:
    import pandas as pd

    arquivo = resolver_entrada(entrada, ARQUIVO_ENTRADA)
    escrever_json(saida, {"accuracy": calcular_acuracia(pd.read_parquet(arquivo))})