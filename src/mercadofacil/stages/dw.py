"""Estágio ``dw``: as 5 categorias de maior receita (ranking)."""
from __future__ import annotations

import csv
from decimal import Decimal
from pathlib import Path
from typing import List, Optional, Tuple

from ..io_utils import dois_decimais, escrever_csv, resolver_entrada

ARQUIVO_ENTRADA = "revenue_by_category.csv"
CABECALHO = ["category", "revenue", "rank"]
TOP = 5


def ler_receitas(caminho: Path) -> List[Tuple[str, Decimal]]:
    texto = caminho.read_bytes().decode("utf-8")
    leitor = csv.DictReader(texto.splitlines())
    return [(l["category"], Decimal(l["revenue"])) for l in leitor]


def ranquear(receitas: List[Tuple[str, Decimal]], top: int = TOP) -> List[Tuple[str, Decimal, int]]:
    ordenadas = sorted(receitas, key=lambda x: (-x[1], x[0]))[:top]
    return [(c, r, i) for i, (c, r) in enumerate(ordenadas, start=1)]


def executar(entrada: Path, saida: Optional[Path], opcoes: dict) -> None:
    arquivo = resolver_entrada(entrada, ARQUIVO_ENTRADA)
    linhas = ranquear(ler_receitas(arquivo))
    escrever_csv(saida, CABECALHO, [(c, dois_decimais(r), k) for c, r, k in linhas])