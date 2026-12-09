"""Estágio viz: dataset do dashboard com a participação de cada categoria.

Entrada: top_categories.csv (saída do estágio dw).
Saída: dashboard_dataset.csv com category,revenue,rank,pct_share.
pct_share = revenue / soma das revenue do arquivo de entrada * 100.
"""

from __future__ import annotations

import logging
from pathlib import Path

from mercadofacil.saida import escrever_csv, fmt2, ler_csv

LOG = logging.getLogger(__name__)


def calcular_participacao(linhas: list[tuple[str, float, int]]) -> list[tuple[str, float, int, float]]:
    """Acrescenta pct_share e ordena por rank."""
    total = sum(receita for _, receita, _ in linhas)
    resultado = []
    for categoria, receita, posicao in sorted(linhas, key=lambda linha: linha[2]):
        participacao = receita / total * 100 if total else 0.0
        resultado.append((categoria, receita, posicao, participacao))
    return resultado


def executar(entrada: Path, saida: Path) -> None:
    """Lê top_categories.csv e grava dashboard_dataset.csv."""
    linhas = [
        (linha["category"], float(linha["revenue"]), int(linha["rank"]))
        for linha in ler_csv(entrada)
    ]
    resultado = calcular_participacao(linhas)
    LOG.info("%d linhas no dataset do dashboard", len(resultado))
    escrever_csv(
        saida,
        ["category", "revenue", "rank", "pct_share"],
        ((c, fmt2(r), p, fmt2(s)) for c, r, p, s in resultado),
    )
