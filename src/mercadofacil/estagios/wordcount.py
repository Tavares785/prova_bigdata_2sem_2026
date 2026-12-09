"""Estágio wordcount no paradigma MapReduce (Hadoop).

As três fases do MapReduce aparecem como funções separadas:

1. split   : divide a entrada em blocos de linhas (como os blocos do HDFS,
             cada um processado por um mapper).
2. map     : cada mapper emite pares (palavra, 1) para o seu bloco.
3. shuffle : os pares são particionados por hash da chave entre os
             reducers e agrupados por chave (palavra -> [1, 1, ...]).
4. reduce  : cada reducer soma a lista de valores de cada chave.

Saída: wordcount.csv com word,count, ordenado por count desc e word asc.
"""

from __future__ import annotations

import logging
import zlib
from collections import defaultdict
from itertools import chain
from pathlib import Path
from typing import Iterable, Iterator

from mercadofacil.saida import escrever_csv

LOG = logging.getLogger(__name__)

LINHAS_POR_BLOCO = 1000
NUM_REDUCERS = 4

Par = tuple[str, int]


def fase_split(linhas: Iterable[str], linhas_por_bloco: int = LINHAS_POR_BLOCO) -> Iterator[list[str]]:
    """Divide a entrada em blocos; cada bloco vai para um mapper."""
    bloco: list[str] = []
    for linha in linhas:
        bloco.append(linha)
        if len(bloco) == linhas_por_bloco:
            yield bloco
            bloco = []
    if bloco:
        yield bloco


def mapper(bloco: list[str]) -> Iterator[Par]:
    """Map: emite (palavra, 1) para cada token separado por espaço."""
    for linha in bloco:
        for palavra in linha.split():
            yield (palavra, 1)


def particionar(palavra: str, num_reducers: int) -> int:
    """Particionador por hash, determinístico (crc32 em vez de hash())."""
    return zlib.crc32(palavra.encode("utf-8")) % num_reducers


def fase_shuffle(pares: Iterable[Par], num_reducers: int = NUM_REDUCERS) -> list[dict[str, list[int]]]:
    """Shuffle: envia cada par ao reducer da sua chave e agrupa por chave."""
    particoes: list[dict[str, list[int]]] = [defaultdict(list) for _ in range(num_reducers)]
    for palavra, valor in pares:
        particoes[particionar(palavra, num_reducers)][palavra].append(valor)
    return particoes


def reducer(palavra: str, valores: list[int]) -> Par:
    """Reduce: soma as ocorrências de uma palavra."""
    return (palavra, sum(valores))


def fase_reduce(particoes: list[dict[str, list[int]]]) -> list[Par]:
    """Executa os reducers de todas as partições e junta os resultados."""
    resultado: list[Par] = []
    for particao in particoes:
        for palavra, valores in particao.items():
            resultado.append(reducer(palavra, valores))
    return resultado


def contar_palavras(linhas: Iterable[str]) -> list[Par]:
    """Encadeia split -> map -> shuffle -> reduce e ordena a saída."""
    blocos = fase_split(linhas)
    pares = chain.from_iterable(mapper(bloco) for bloco in blocos)
    particoes = fase_shuffle(pares)
    contagens = fase_reduce(particoes)
    contagens.sort(key=lambda par: (-par[1], par[0]))
    return contagens


def executar(entrada: Path, saida: Path) -> None:
    """Lê titles.txt e grava wordcount.csv."""
    with open(entrada, encoding="utf-8") as arq:
        contagens = contar_palavras(arq)
    LOG.info("%d palavras distintas", len(contagens))
    escrever_csv(saida, ["word", "count"], contagens)
