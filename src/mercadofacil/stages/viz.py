"""Estágio ``viz``: dataset do dashboard com a participação percentual de cada categoria."""
from __future__ import annotations

import csv
from pathlib import Path
from typing import List, Optional, Tuple

from ..io_utils import dois_decimais, escrever_csv, resolver_entrada

ARQUIVO_ENTRADA = "top_categories.csv"
CABECALHO = ["category", "revenue", "rank", "pct_share"]


def ler_top(caminho: Path) -> List[Tuple[str, float, int]]:
    texto = caminho.read_bytes().decode("utf-8")
    return [(l["category"], float(l["revenue"]), int(l["rank"])) for l in csv.DictReader(texto.splitlines())]


def com_participacao(linhas: List[Tuple[str, float, int]]) -> List[Tuple[str, str, int, str]]:
    """``pct_share = revenue / soma * 100`` (float, fórmula literal do README); soma 0 dá ``0.00``."""
    total = sum(r for _, r, _ in linhas)
    saida = []
    for categoria, receita, rank in sorted(linhas, key=lambda x: x[2]):
        pct = receita / total * 100 if total else 0.0
        saida.append((categoria, dois_decimais(receita), rank, dois_decimais(pct)))
    return saida


def executar(entrada: Path, saida: Optional[Path], opcoes: dict) -> None:
    arquivo = resolver_entrada(entrada, ARQUIVO_ENTRADA)
    escrever_csv(saida, CABECALHO, com_participacao(ler_top(arquivo)))