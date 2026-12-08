"""Testes do estágio nlp."""
from conftest import AMOSTRA
from mercadofacil.stages import nlp
from util_estagios import ler_csv, linhas_json, rodar

POS = "excelente adorei recomendo otima rapida satisfeito perfeito funcionou bem gostei muito bastante super qualidade"
NEG = "pessimo quebrou nao ruim defeito horrivel decepcionado fraco perda"


def test_lexico_identico_ao_readme():
    assert nlp.POSITIVOS == frozenset(POS.split()) and len(nlp.POSITIVOS) == 14
    assert nlp.NEGATIVOS == frozenset(NEG.split()) and len(nlp.NEGATIVOS) == 9


def test_conta_ocorrencias_e_nao_tokens_distintos():
    # 2 ocorrências de positivo contra 1 negativo: ocorrências dão pos; distintos dariam empate (neu)
    assert nlp.sentimento("excelente excelente nao".split()) == "pos"
    assert nlp.sentimento("nao nao excelente".split()) == "neg"


def test_empate_e_zero_a_zero_dao_neu():
    assert nlp.sentimento("excelente nao".split()) == "neu"
    assert nlp.sentimento("nada a ver".split()) == "neu"
    assert nlp.sentimento([]) == "neu"


def test_nao_altera_caixa():
    assert nlp.sentimento(["Excelente"]) == "neu"


def esperado():
    saida = []
    for r in linhas_json("reviews.jsonl"):
        t = r["text"].split()
        p = sum(x in POS.split() for x in t)
        n = sum(x in NEG.split() for x in t)
        saida.append([r["review_id"], str(len(t)), "pos" if p > n else "neg" if n > p else "neu"])
    return sorted(saida)


def test_cli_igual_ao_calculo_independente(tmp_path):
    saida = tmp_path / "sentiment.csv"
    r = rodar("nlp", AMOSTRA / "reviews.jsonl", saida)
    assert r.returncode == 0, r.stderr
    linhas = ler_csv(saida)
    assert linhas[0] == ["review_id", "tokens", "sentiment"]
    assert linhas[1:] == esperado()
    assert len(linhas) - 1 == 15


def test_ordem_por_review_id_e_texto_vazio(tmp_path):
    ent = tmp_path / "r.jsonl"
    ent.write_text(
        '{"review_id":"rev-2","product_id":1,"rating":5,"text":"super"}\n'
        '{"review_id":"rev-1","product_id":1,"rating":1,"text":""}\r\n', encoding="utf-8", newline="")
    saida = tmp_path / "o.csv"
    assert rodar("nlp", ent, saida).returncode == 0
    assert ler_csv(saida) == [["review_id", "tokens", "sentiment"], ["rev-1", "0", "neu"], ["rev-2", "1", "pos"]]