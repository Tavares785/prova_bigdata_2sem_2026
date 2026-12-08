"""Estagio ``wordcount``: contagem de palavras no paradigma MapReduce (Hadoop/HDFS).

Este estágio não utiliza Hadoop: nem HDFS, nem YARN, nem Hadoop Streaming, e tambem
nao usa Spark. Ele reproduz, em Python puro e numa unica maquina, as fases do
paradigma de forma explicita e nomeada, uma funcao por fase:

    1. SPLIT           ``input_splits``              divide a entrada em blocos de linhas
                                                     (analogos aos blocos do HDFS)
    2. MAP             ``map_task``                  emite ``(palavra, 1)`` por ocorrencia
    3. COMBINE         ``combiner``                  soma local, por split, antes do shuffle
    4. PARTITION       ``partitioner`` e             decide o reducer dono de cada palavra e
                       ``distribuir_para_reducers``  envia a cada reducer o que e dele
    5. SHUFFLE / SORT  ``shuffle_sort``              agrupa por chave e ordena as chaves
    6. REDUCE          ``reduce_task``               soma os valores de cada chave
       (merge)         ``merge_saida``               junta os reducers e aplica a ordem do contrato

Map e reduce rodam em ``multiprocessing.Pool``: cada split e cada particao e uma tarefa.

Contrato (README, secao 4): entrada ``titles.txt``; saida ``wordcount.csv`` com
cabecalho ``word,count``; palavra = token de ``str.split()``, sem alterar maiusculas e
minusculas; ordem ``count`` decrescente e, em empate, ``word`` crescente (ponto de codigo).

Limitações: a entrada inteira é lida em memória antes de ser dividida. É uma
implementação didática das fases, em uma única máquina, sem tolerância a falhas e sem
localidade de dados.
"""
from __future__ import annotations

import math
import os
import zlib
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from ..io_utils import escrever_csv, ler_linhas, resolver_entrada

Par = Tuple[str, int]
Grupo = Tuple[str, List[int]]

ARQUIVO_ENTRADA = "titles.txt"
CABECALHO = ["word", "count"]
NUM_REDUCERS = 2
NUM_SPLITS_ALVO = 4
MAX_PROCESSOS = 4


# --- fase 1: SPLIT -----------------------------------------------------------

def input_splits(linhas: Sequence[str], linhas_por_split: int) -> List[List[str]]:
    """Fase 1 (split): divide as linhas em blocos de ``linhas_por_split`` linhas."""
    if linhas_por_split < 1:
        raise ValueError(f"linhas_por_split deve ser >= 1, recebido {linhas_por_split}")
    return [list(linhas[i:i + linhas_por_split]) for i in range(0, len(linhas), linhas_por_split)]


# --- fase 2: MAP -------------------------------------------------------------

def map_task(split: Sequence[str]) -> List[Par]:
    """Fase 2 (map): para cada palavra (``str.split()``, sem mudar a caixa) emite ``(palavra, 1)``."""
    pares: List[Par] = []
    for linha in split:
        for palavra in linha.split():
            pares.append((palavra, 1))
    return pares


# --- fase 3: COMBINE ---------------------------------------------------------

def combiner(pares: Sequence[Par]) -> List[Par]:
    """Fase 3 (combine): soma localmente os pares de um split; as chaves ficam unicas."""
    somas: Dict[str, int] = {}
    for palavra, valor in pares:
        somas[palavra] = somas.get(palavra, 0) + valor
    return list(somas.items())


# --- fase 4: PARTITION -------------------------------------------------------

def partitioner(palavra: str, num_reducers: int) -> int:
    """Fase 4 (partition): reducer dono da palavra, ``crc32(palavra) % num_reducers``.

    Usa ``zlib.crc32`` e nao ``hash()``: o ``hash`` de ``str`` muda a cada execucao
    (``PYTHONHASHSEED``), o que quebraria o determinismo.
    """
    if num_reducers < 1:
        raise ValueError(f"num_reducers deve ser >= 1, recebido {num_reducers}")
    return zlib.crc32(palavra.encode("utf-8")) % num_reducers


def distribuir_para_reducers(saidas_dos_maps: Sequence[Sequence[Par]], num_reducers: int) -> List[List[Par]]:
    """Fase 4 (partition): envia cada par ao reducer escolhido pelo ``partitioner``."""
    particoes: List[List[Par]] = [[] for _ in range(num_reducers)]
    for saida in saidas_dos_maps:
        for palavra, valor in saida:
            particoes[partitioner(palavra, num_reducers)].append((palavra, valor))
    return particoes


# --- fase 5: SHUFFLE / SORT --------------------------------------------------

def shuffle_sort(pares: Sequence[Par]) -> List[Grupo]:
    """Fase 5 (shuffle/sort): agrupa os valores por chave e ordena as chaves (ponto de codigo)."""
    grupos: Dict[str, List[int]] = defaultdict(list)
    for palavra, valor in pares:
        grupos[palavra].append(valor)
    return [(palavra, grupos[palavra]) for palavra in sorted(grupos)]


# --- fase 6: REDUCE ----------------------------------------------------------

def reduce_task(grupos: Sequence[Grupo]) -> List[Par]:
    """Fase 6 (reduce): soma os valores de cada chave."""
    return [(palavra, sum(valores)) for palavra, valores in grupos]


def merge_saida(saidas_dos_reducers: Sequence[Sequence[Par]]) -> List[Par]:
    """Junta as saidas dos reducers e aplica a ordem do contrato: count desc, word asc."""
    juntos = [par for saida in saidas_dos_reducers for par in saida]
    return sorted(juntos, key=lambda par: (-par[1], par[0]))


# --- tarefas executadas pelo Pool --------------------------------------------

def _tarefa_map(split: Sequence[str]) -> List[Par]:
    """Uma tarefa de map: map + combine sobre um split (como no Hadoop, o combiner roda no mapper)."""
    return combiner(map_task(split))


def _tarefa_reduce(particao: Sequence[Par]) -> List[Par]:
    """Uma tarefa de reduce: shuffle/sort + reduce sobre a particao de um reducer."""
    return reduce_task(shuffle_sort(particao))


# --- orquestracao ------------------------------------------------------------

def _linhas_por_split_padrao(total_linhas: int) -> int:
    """Tamanho de split para que a entrada gere cerca de ``NUM_SPLITS_ALVO`` splits."""
    return max(1, math.ceil(total_linhas / NUM_SPLITS_ALVO))


def executar_mapreduce(
    linhas: Sequence[str],
    linhas_por_split: Optional[int] = None,
    num_reducers: int = NUM_REDUCERS,
    processos: Optional[int] = None,
) -> List[Par]:
    """Executa as seis fases e devolve ``[(palavra, contagem), ...]`` ja na ordem do contrato.

    ``processos=1`` roda tudo em serie (sem ``Pool``); ``None`` escolhe ate
    ``MAX_PROCESSOS`` conforme o numero de splits e de CPUs.
    """
    if num_reducers < 1:
        raise ValueError(f"num_reducers deve ser >= 1, recebido {num_reducers}")
    if linhas_por_split is None:
        linhas_por_split = _linhas_por_split_padrao(len(linhas))
    splits = input_splits(linhas, linhas_por_split)
    if processos is None:
        processos = min(os.cpu_count() or 1, len(splits), MAX_PROCESSOS)

    if processos <= 1 or not splits:
        saidas_dos_maps = [_tarefa_map(split) for split in splits]
        particoes = distribuir_para_reducers(saidas_dos_maps, num_reducers)
        saidas_dos_reducers = [_tarefa_reduce(particao) for particao in particoes]
    else:
        with Pool(processes=processos) as pool:
            saidas_dos_maps = pool.map(_tarefa_map, splits)
            particoes = distribuir_para_reducers(saidas_dos_maps, num_reducers)
            saidas_dos_reducers = pool.map(_tarefa_reduce, particoes)
    return merge_saida(saidas_dos_reducers)


# --- ponto de entrada do estagio ---------------------------------------------

def executar(entrada: Path, saida: Optional[Path], opcoes: dict) -> None:
    """Le ``titles.txt`` (arquivo, ou diretorio que o contem) e grava ``wordcount.csv`` em ``saida``."""
    arquivo = resolver_entrada(entrada, ARQUIVO_ENTRADA)
    linhas = ler_linhas(arquivo)
    resultado = executar_mapreduce(linhas)
    escrever_csv(saida, CABECALHO, resultado)
