"""Regras do estágio nlp."""

import pandas as pd

from mercadofacil.estagios import nlp


def test_classificacao_por_lexico():
    assert nlp.classificar("produto excelente adorei".split()) == "pos"
    assert nlp.classificar("ruim defeito mas bem".split()) == "neg"
    # Empate 1 x 1 e empate 0 x 0 dão neu.
    assert nlp.classificar("pessimo quebrou rapido nao recomendo".split()) == "neg"
    assert nlp.classificar("nao recomendo".split()) == "neu"
    assert nlp.classificar("nada a declarar".split()) == "neu"
    assert nlp.classificar([]) == "neu"


def test_tokens_repetidos_contam_mais_de_uma_vez():
    assert nlp.classificar("ruim bem bem".split()) == "pos"


def test_comparacao_exata_sem_mudar_caixa():
    assert nlp.classificar("Excelente".split()) == "neu"


def test_contagem_de_tokens_e_ordenacao():
    reviews = [
        {"review_id": "rev-2", "text": "a  b\tc"},
        {"review_id": "rev-1", "text": ""},
    ]
    assert nlp.analisar(reviews) == [("rev-1", 0, "neu"), ("rev-2", 3, "neu")]


def test_amostra_confere_com_pandas(amostra, saidas_amostra):
    reviews = pd.read_json(amostra / "reviews.jsonl", lines=True).sort_values("review_id")
    pos = set(nlp.POSITIVAS)
    neg = set(nlp.NEGATIVAS)

    def sentimento(texto: str) -> str:
        p = sum(t in pos for t in texto.split())
        n = sum(t in neg for t in texto.split())
        return "pos" if p > n else "neg" if n > p else "neu"

    esperado = pd.DataFrame(
        {
            "review_id": reviews["review_id"],
            "tokens": reviews["text"].str.split().str.len(),
            "sentiment": reviews["text"].map(sentimento),
        }
    ).reset_index(drop=True)
    obtido = pd.read_csv(saidas_amostra / "sentiment.csv")
    pd.testing.assert_frame_equal(obtido, esperado)
