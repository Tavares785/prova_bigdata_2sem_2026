"""Testes do estágio nosql e do round-trip parser/printer."""
import json
from collections import Counter
from pathlib import Path

from hypothesis import given, settings, strategies as st

from conftest import AMOSTRA
from mercadofacil.stages import nosql
from util_estagios import ler_csv, produtos, rodar

TEXTO = (AMOSTRA / "products.json").read_bytes().decode("utf-8")
CAMPOS = ["product_id", "category", "brand", "price", "title"]


def test_parse_normaliza_tipos_e_ordem_de_campos():
    docs = nosql.parse('[{"title": "t", "price": "3", "brand": "b", "category": "c", "product_id": "2000"}]')
    assert list(docs[0].keys()) == CAMPOS
    assert docs[0]["product_id"] == 2000 and isinstance(docs[0]["product_id"], int)
    assert docs[0]["price"] == 3.0 and isinstance(docs[0]["price"], float)


def test_round_trip_na_amostra():
    p = nosql.parse(TEXTO)
    assert nosql.parse(nosql.imprimir(p)) == p
    assert nosql.imprimir(nosql.parse(nosql.imprimir(p))) == nosql.imprimir(p)


produto = st.fixed_dictionaries({
    "product_id": st.integers(min_value=0, max_value=10**9),
    "category": st.text(min_size=0, max_size=12),
    "brand": st.text(min_size=0, max_size=12),
    "price": st.floats(min_value=0, max_value=1e6, allow_nan=False, allow_infinity=False),
    "title": st.text(min_size=0, max_size=30),
})


@settings(max_examples=100, deadline=None)
@given(st.lists(produto, max_size=15))
def test_round_trip_propriedade(lista):
    x = json.dumps(lista)
    p = nosql.parse(x)
    assert nosql.parse(nosql.imprimir(p)) == p


def test_parse_rejeita_nao_array_e_campo_faltando():
    for ruim in ('{"a": 1}', '[{"product_id": 1}]'):
        try:
            nosql.parse(ruim)
        except ValueError:
            continue
        raise AssertionError("deveria falhar")


def test_agregacao_igual_ao_counter():
    esperado = Counter(p["category"] for p in produtos())
    assert nosql.consulta_produtos_por_categoria(nosql.parse(TEXTO)) == dict(esperado)


def test_colecao_group_sum_de_campo():
    c = nosql.Colecao([{"k": "a", "v": 2}, {"k": "a", "v": 3}, {"k": "b", "v": 1}])
    r = c.aggregate([{"$group": {"_id": "$k", "s": {"$sum": "$v"}}}])
    assert {x["_id"]: x["s"] for x in r} == {"a": 5, "b": 1}


def test_cli_json_com_chaves_ordenadas(tmp_path):
    saida = tmp_path / "catalog_query.json"
    r = rodar("nosql", AMOSTRA / "products.json", saida)
    assert r.returncode == 0, r.stderr
    obj = json.loads(saida.read_text(encoding="utf-8"))
    assert list(obj) == sorted(obj)
    assert obj == dict(Counter(p["category"] for p in produtos()))
    assert sum(obj.values()) == len(produtos())


def test_documenta_que_e_didatico_sem_mongodb():
    doc = Path(nosql.__file__).read_text(encoding="utf-8")
    assert "Não usa" in doc and "MongoDB" in doc and "didática" in doc