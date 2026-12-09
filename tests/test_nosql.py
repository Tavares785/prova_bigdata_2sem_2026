"""Regras do estágio nosql, incluindo a propriedade de round-trip."""

import json
from collections import Counter

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from mercadofacil.estagios import nosql

# --- geradores de produtos para o teste de propriedade -----------------------

_texto = st.text(max_size=20)
_id = st.one_of(
    st.integers(min_value=0, max_value=10**12),
    st.integers(min_value=0, max_value=10**12).map(str),  # id como texto
)
_preco = st.one_of(
    st.floats(allow_nan=False, allow_infinity=False, width=64),
    st.integers(min_value=-(10**9), max_value=10**9),  # preço inteiro
    st.decimals(min_value=0, max_value=10**6, places=2, allow_nan=False).map(str),  # texto
)
_produto = st.fixed_dictionaries(
    {"product_id": _id, "category": _texto, "brand": _texto, "price": _preco, "title": _texto}
)


@st.composite
def _catalogo_json(draw) -> str:
    """Texto JSON de um catálogo com campos embaralhados."""
    produtos = draw(st.lists(_produto, max_size=8))
    embaralhados = [dict(draw(st.permutations(list(p.items())))) for p in produtos]
    return json.dumps(embaralhados, ensure_ascii=draw(st.booleans()))


@settings(max_examples=300, deadline=None)
@given(_catalogo_json())
def test_round_trip_parse_print_parse(texto):
    primeiro = nosql.parse(texto)
    segundo = nosql.parse(nosql.imprimir(primeiro))
    assert segundo == primeiro
    # dict == dict ignora ordem; a ordem dos campos é conferida à parte.
    assert [list(d) for d in segundo] == [list(d) for d in primeiro]


@settings(max_examples=100, deadline=None)
@given(_catalogo_json())
def test_parser_normaliza_tipos_e_ordem(texto):
    for doc in nosql.parse(texto):
        assert list(doc)[:5] == list(nosql.CAMPOS)
        assert type(doc["product_id"]) is int
        assert type(doc["price"]) is float


def test_round_trip_na_amostra(amostra):
    texto = (amostra / "products.json").read_text(encoding="utf-8")
    assert nosql.parse(nosql.imprimir(nosql.parse(texto))) == nosql.parse(texto)


def test_parser_rejeita_produto_incompleto_e_preco_invalido():
    with pytest.raises(ValueError):
        nosql.parse('[{"product_id": 1}]')
    with pytest.raises(ValueError):
        nosql.parse('[{"product_id": 1, "category": "a", "brand": "b", "price": "NaN", "title": "t"}]')


def test_agregacao_estilo_mongodb():
    colecao = nosql.ColecaoDocumentos("teste")
    colecao.inserir_muitos(
        [{"category": "b", "v": 2}, {"category": "a", "v": 1}, {"category": "b", "v": 3}]
    )
    resultado = colecao.agregar(
        [
            {"$match": {"category": "b"}},
            {"$group": {"_id": "$category", "total": {"$sum": "$v"}, "n": {"$sum": 1}}},
        ]
    )
    assert resultado == [{"_id": "b", "total": 5, "n": 2}]
    ordenado = colecao.agregar(nosql.PIPELINE_POR_CATEGORIA)
    assert [d["_id"] for d in ordenado] == ["a", "b"]


def test_amostra_confere_com_counter(amostra, saidas_amostra):
    produtos = json.loads((amostra / "products.json").read_text(encoding="utf-8"))
    esperado = dict(sorted(Counter(p["category"] for p in produtos).items()))
    texto = (saidas_amostra / "catalog_query.json").read_text(encoding="utf-8")
    obtido = json.loads(texto)
    assert obtido == esperado
    assert list(obtido) == sorted(obtido)  # chaves ordenadas no arquivo
