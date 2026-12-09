"""Estágio ml: árvore de decisão para prever conversão (compra).

Configuração fixada pelo enunciado para o resultado ser reproduzível.
event_type_idx NÃO entra nas features: ele codifica o próprio rótulo
(converteu = 1 exatamente quando event_type é purchase), o que seria
vazamento de dados.

Saída: ml_metrics.json no formato {"accuracy": <float>}.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd
from sklearn.metrics import accuracy_score
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier

from mercadofacil.saida import escrever_json

LOG = logging.getLogger(__name__)

FEATURES: list[str] = ["price", "price_ratio", "user_bucket"]
ROTULO = "converteu"


def treinar_e_avaliar(dados: pd.DataFrame) -> float:
    """Treina a árvore e devolve a acurácia no teste, com 4 casas."""
    faltando = [c for c in FEATURES + [ROTULO] if c not in dados.columns]
    if faltando:
        raise ValueError(f"colunas ausentes em features.parquet: {faltando}")

    X = dados[FEATURES]
    y = dados[ROTULO]
    X_treino, X_teste, y_treino, y_teste = train_test_split(
        X, y, test_size=0.3, random_state=42, shuffle=True
    )
    modelo = DecisionTreeClassifier(random_state=42)
    modelo.fit(X_treino, y_treino)
    acuracia = accuracy_score(y_teste, modelo.predict(X_teste))
    LOG.info("treino=%d teste=%d", len(X_treino), len(X_teste))
    return round(float(acuracia), 4)


def executar(entrada: Path, saida: Path) -> None:
    """Lê features.parquet e grava ml_metrics.json."""
    dados = pd.read_parquet(entrada)
    acuracia = treinar_e_avaliar(dados)
    LOG.info("acurácia no teste: %.4f", acuracia)
    escrever_json(saida, {"accuracy": acuracia})
