"""Propriedade obrigatória do nosql: parse(print(parse(x))) == parse(x)."""
import json

from hypothesis import given, settings
from hypothesis import strategies as st

from mercadofacil.stages.nosql import FIELD_ORDER, parse, print_catalog

product = st.fixed_dictionaries({
    "product_id": st.one_of(st.integers(0, 10**9), st.integers(0, 10**9).map(str)),
    "category": st.text(max_size=20),
    "brand": st.text(max_size=20),
    "price": st.one_of(
        st.floats(min_value=0, max_value=1e7, allow_nan=False, allow_infinity=False),
        st.integers(0, 10**6),
    ),
    "title": st.text(max_size=40),
})


@settings(max_examples=300, deadline=None)
@given(st.lists(product, max_size=20))
def test_roundtrip_propriedade(products):
    x = json.dumps(products, ensure_ascii=False)
    assert parse(print_catalog(parse(x))) == parse(x)


def test_roundtrip_na_amostra(sample):
    x = (sample / "products.json").read_text(encoding="utf-8")
    once = parse(x)
    assert parse(print_catalog(once)) == once


def test_parser_normaliza_tipos_e_ordem():
    x = '[{"title": "t", "price": "10", "brand": "b", "category": "c", "product_id": "7"}]'
    (doc,) = parse(x)
    assert list(doc) == list(FIELD_ORDER)
    assert doc["product_id"] == 7 and isinstance(doc["product_id"], int)
    assert doc["price"] == 10.0 and isinstance(doc["price"], float)
