"""Estágio ``nlp``: contagem de tokens e sentimento por léxico.

O sentimento conta **ocorrências** de tokens (um token repetido conta cada vez).
Sem tratamento de negação, caixa, acentos ou pontuação: ``str.split()`` apenas.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from ..io_utils import escrever_csv, ler_linhas, resolver_entrada

ARQUIVO_ENTRADA = "reviews.jsonl"
CABECALHO = ["review_id", "tokens", "sentiment"]
POSITIVOS = frozenset(
    "excelente adorei recomendo otima rapida satisfeito perfeito funcionou bem gostei muito bastante super qualidade".split()
)
NEGATIVOS = frozenset("pessimo quebrou nao ruim defeito horrivel decepcionado fraco perda".split())


def sentimento(tokens: List[str]) -> str:
    pos = sum(1 for t in tokens if t in POSITIVOS)
    neg = sum(1 for t in tokens if t in NEGATIVOS)
    return "pos" if pos > neg else "neg" if neg > pos else "neu"


def classificar(review: Dict) -> Tuple[str, int, str]:
    tokens = review["text"].split()
    return review["review_id"], len(tokens), sentimento(tokens)


def executar(entrada: Path, saida: Optional[Path], opcoes: dict) -> None:
    arquivo = resolver_entrada(entrada, ARQUIVO_ENTRADA)
    reviews = [json.loads(l) for l in ler_linhas(arquivo) if l.strip()]
    linhas = sorted((classificar(r) for r in reviews), key=lambda x: x[0])
    escrever_csv(saida, CABECALHO, linhas)