"""Regras do estágio wordcount."""

from collections import Counter

import pandas as pd

from mercadofacil.estagios import wordcount as wc


def test_fases_map_shuffle_reduce_sao_explicitas():
    pares = list(wc.mapper(["a b a"]))
    assert pares == [("a", 1), ("b", 1), ("a", 1)]

    particoes = wc.fase_shuffle(pares, num_reducers=2)
    agrupado = {k: v for p in particoes for k, v in p.items()}
    assert agrupado == {"a": [1, 1], "b": [1]}
    # Cada chave cai em exatamente uma partição.
    assert sum(len(p) for p in particoes) == 2

    assert wc.reducer("a", [1, 1]) == ("a", 2)


def test_split_respeita_tamanho_do_bloco():
    blocos = list(wc.fase_split(["l1", "l2", "l3"], linhas_por_bloco=2))
    assert blocos == [["l1", "l2"], ["l3"]]


def test_nao_altera_caixa_e_usa_split_padrao():
    resultado = dict(wc.contar_palavras(["Casa casa\tCASA  casa\n"]))
    assert resultado == {"casa": 2, "Casa": 1, "CASA": 1}


def test_ordena_count_desc_e_word_asc():
    resultado = wc.contar_palavras(["b a", "c b", "a d"])
    assert resultado == [("a", 2), ("b", 2), ("c", 1), ("d", 1)]


def test_independe_do_numero_de_reducers():
    linhas = ["x y z x", "y x"] * 50
    esperado = sorted(Counter(" ".join(linhas).split()).items(), key=lambda p: (-p[1], p[0]))
    for n in (1, 3, 7):
        pares = (p for bloco in wc.fase_split(linhas, 3) for p in wc.mapper(bloco))
        obtido = sorted(wc.fase_reduce(wc.fase_shuffle(pares, n)), key=lambda p: (-p[1], p[0]))
        assert obtido == esperado


def test_amostra_confere_com_counter(amostra, saidas_amostra):
    texto = (amostra / "titles.txt").read_text(encoding="utf-8")
    esperado = sorted(Counter(texto.split()).items(), key=lambda p: (-p[1], p[0]))
    obtido = pd.read_csv(saidas_amostra / "wordcount.csv", keep_default_na=False)
    assert list(obtido.columns) == ["word", "count"]
    assert list(obtido.itertuples(index=False, name=None)) == esperado
