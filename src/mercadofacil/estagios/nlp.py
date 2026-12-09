"""Estágio nlp: sentimento por léxico sobre reviews.jsonl.

Saída: sentiment.csv com review_id,tokens,sentiment, ordenado por review_id.
"""

from __future__ import annotations

import logging
from pathlib import Path

from mercadofacil.saida import escrever_csv, ler_jsonl

LOG = logging.getLogger(__name__)

# Léxicos do enunciado. frozenset: busca O(1) por token.
POSITIVAS: frozenset[str] = frozenset(
    "excelente adorei recomendo otima rapida satisfeito perfeito funcionou "
    "bem gostei muito bastante super qualidade".split()
)
NEGATIVAS: frozenset[str] = frozenset(
    "pessimo quebrou nao ruim defeito horrivel decepcionado fraco perda".split()
)


def tokenizar(texto: str) -> list[str]:
    """Separa por espaço em branco, sem mudar caixa nem remover pontuação."""
    return texto.split()


def classificar(tokens: list[str]) -> str:
    """Compara a contagem de tokens positivos e negativos (empate dá neu)."""
    positivos = sum(1 for t in tokens if t in POSITIVAS)
    negativos = sum(1 for t in tokens if t in NEGATIVAS)
    if positivos > negativos:
        return "pos"
    if negativos > positivos:
        return "neg"
    return "neu"


def analisar(reviews: list[dict]) -> list[tuple[str, int, str]]:
    """Devolve (review_id, tokens, sentiment) ordenado por review_id."""
    linhas = []
    for review in reviews:
        tokens = tokenizar(review.get("text") or "")
        linhas.append((str(review["review_id"]), len(tokens), classificar(tokens)))
    linhas.sort(key=lambda linha: linha[0])
    return linhas


def executar(entrada: Path, saida: Path) -> None:
    """Lê reviews.jsonl e grava sentiment.csv."""
    linhas = analisar(list(ler_jsonl(entrada)))
    LOG.info("%d reviews classificadas", len(linhas))
    escrever_csv(saida, ["review_id", "tokens", "sentiment"], linhas)
