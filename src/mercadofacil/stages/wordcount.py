"""Estágio wordcount — MapReduce com as fases explícitas.

Reproduz o fluxo de um job Hadoop MapReduce, sem cluster:

1. **Input split**: o arquivo é dividido em blocos de linhas (como o HDFS divide
   o arquivo em blocos e o YARN agenda um map task por split).
2. **Map**: cada split é processado de forma independente e emite pares
   ``(palavra, 1)``. Os mappers rodam em paralelo (pool de processos).
3. **Combine** (opcional no Hadoop): soma local por mapper, reduzindo o volume
   que atravessa a "rede" no shuffle.
4. **Shuffle & sort**: cada par vai para um reducer escolhido por
   ``particao = hash(chave) % R``; dentro do reducer, os pares são ordenados por
   chave e agrupados.
5. **Reduce**: cada reducer soma os valores de cada chave.
6. **Output**: junção das saídas dos reducers e ordenação final pedida no contrato.
"""
from __future__ import annotations

import zlib
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import groupby
from operator import itemgetter
from pathlib import Path
from typing import Iterable, Iterator

from mercadofacil.io_utils import resolve_file, write_csv

NUM_MAPPERS = 4
NUM_REDUCERS = 3

Pair = tuple[str, int]


# 1. Input split ---------------------------------------------------------------
def input_splits(lines: list[str], num_splits: int) -> list[list[str]]:
    size = max(1, -(-len(lines) // num_splits))  # divisão com teto
    return [lines[i:i + size] for i in range(0, len(lines), size)]


# 2. Map -----------------------------------------------------------------------
def mapper(line: str) -> Iterator[Pair]:
    for word in line.split():  # palavra = token separado por espaço, sem mudar caixa
        yield word, 1


# 3. Combine -------------------------------------------------------------------
def combiner(pairs: Iterable[Pair]) -> list[Pair]:
    local: dict[str, int] = defaultdict(int)
    for word, count in pairs:
        local[word] += count
    return list(local.items())


def map_task(split: list[str]) -> list[Pair]:
    """Um map task: aplica o mapper a cada linha do split e combina localmente."""
    return combiner(pair for line in split for pair in mapper(line))


# 4. Shuffle & sort --------------------------------------------------------------
def partitioner(key: str, num_reducers: int) -> int:
    # crc32 é determinístico entre processos (o hash() do Python não é).
    return zlib.crc32(key.encode("utf-8")) % num_reducers


def shuffle_and_sort(map_outputs: Iterable[list[Pair]], num_reducers: int) -> list[list[Pair]]:
    partitions: list[list[Pair]] = [[] for _ in range(num_reducers)]
    for output in map_outputs:
        for word, count in output:
            partitions[partitioner(word, num_reducers)].append((word, count))
    for part in partitions:
        part.sort(key=itemgetter(0))
    return partitions


# 5. Reduce ----------------------------------------------------------------------
def reducer(key: str, values: Iterable[int]) -> Pair:
    return key, sum(values)


def reduce_task(partition: list[Pair]) -> list[Pair]:
    return [
        reducer(key, (count for _, count in group))
        for key, group in groupby(partition, key=itemgetter(0))
    ]


# Driver -------------------------------------------------------------------------
def word_count(lines: list[str], parallel: bool = True) -> list[Pair]:
    splits = input_splits(lines, NUM_MAPPERS)
    if parallel and len(splits) > 1:
        with ProcessPoolExecutor(max_workers=min(NUM_MAPPERS, len(splits))) as pool:
            map_outputs = list(pool.map(map_task, splits))
    else:
        map_outputs = [map_task(s) for s in splits]

    partitions = shuffle_and_sort(map_outputs, NUM_REDUCERS)
    reduced = [pair for part in partitions for pair in reduce_task(part)]
    # 6. Saída: count decrescente; empate por word crescente.
    return sorted(reduced, key=lambda p: (-p[1], p[0]))


def run(input_path: Path, output_path: Path) -> None:
    src = resolve_file(input_path, "titles.txt")
    lines = src.read_text(encoding="utf-8").splitlines()
    write_csv(output_path, ["word", "count"], word_count(lines))
