import json

from hypothesis import given, strategies as st

from pipeline_app.stages import parse_catalog, print_catalog, run_nosql


@given(
    st.lists(
        st.fixed_dictionaries(
            {
                "product_id": st.integers(min_value=0, max_value=10**9),
                "category": st.text(max_size=20),
                "brand": st.text(max_size=20),
                "price": st.floats(
                    allow_nan=False,
                    allow_infinity=False,
                    min_value=0,
                    max_value=10**6,
                ),
                "title": st.text(max_size=50),
            }
        ),
        max_size=25,
    )
)
def test_catalog_round_trip_preserves_canonical_records(products):
    normalized = parse_catalog(products)

    assert parse_catalog(print_catalog(normalized)) == normalized
    assert all(tuple(product) == (
        "product_id",
        "category",
        "brand",
        "price",
        "title",
    ) for product in normalized)


def test_nosql_counts_products_and_sorts_categories(tmp_path):
    source = tmp_path / "products.json"
    output = tmp_path / "catalog_query.json"
    source.write_text(
        json.dumps(
            [
                {
                    "product_id": "2",
                    "category": "z",
                    "brand": "b",
                    "price": "2.5",
                    "title": "second",
                },
                {
                    "product_id": "1",
                    "category": "a",
                    "brand": "b",
                    "price": "1.5",
                    "title": "first",
                },
                {
                    "product_id": "3",
                    "category": "z",
                    "brand": "b",
                    "price": "3.5",
                    "title": "third",
                },
            ]
        ),
        encoding="utf-8",
    )

    run_nosql(source, output)

    assert json.loads(output.read_text(encoding="utf-8")) == {"a": 1, "z": 2}
