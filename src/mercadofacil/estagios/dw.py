"""Estágio dw: ranking das categorias por receita (top 5).

Entrada: revenue_by_category.csv (saída do estágio sql).
Saída: top_categories.csv com category,revenue,rank, ordenado por rank.
"""

from __future__ import annotations

import logging
from pathlib import Path

from mercadofacil.saida import escrever_csv, fmt2, ler_csv

LOG = logging.getLogger(__name__)

TOP_N = 5


def ranquear(receitas: list[tuple[str, float]], top_n: int = TOP_N) -> list[tuple[str, float, int]]:
    """Ordena por receita desc (empate: category asc) e numera a partir de 1."""
    ordenadas = sorted(receitas, key=lambda item: (-item[1], item[0]))
    return [(categoria, receita, posicao) for posicao, (categoria, receita) in enumerate(ordenadas[:top_n], start=1)]


def executar(entrada: Path, saida: Path) -> None:
    """Lê revenue_by_category.csv e grava top_categories.csv."""
    receitas = [(linha["category"], float(linha["revenue"])) for linha in ler_csv(entrada)]
    ranking = ranquear(receitas)
    LOG.info("%d categorias no ranking", len(ranking))
    escrever_csv(
        saida,
        ["category", "revenue", "rank"],
        ((categoria, fmt2(receita), posicao) for categoria, receita, posicao in ranking),
    )
