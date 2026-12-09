import csv
import json

from pipeline_app.stages import run_dw, run_nlp, run_viz


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def test_nlp_counts_tokens_and_resolves_ties_as_neutral(tmp_path):
    source = tmp_path / "reviews.jsonl"
    output = tmp_path / "sentiment.csv"
    source.write_text(
        "\n".join(
            [
                json.dumps({"review_id": "rev-2", "text": "otima ruim"}),
                json.dumps({"review_id": "rev-1", "text": "excelente produto"}),
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    run_nlp(source, output)

    assert read_csv(output) == [
        {"review_id": "rev-1", "tokens": "2", "sentiment": "pos"},
        {"review_id": "rev-2", "tokens": "2", "sentiment": "neu"},
    ]


def test_dw_applies_revenue_tie_break_and_keeps_five(tmp_path):
    source = tmp_path / "revenue.csv"
    output = tmp_path / "top.csv"
    source.write_text(
        "category,revenue\nz,10.00\na,10.00\nb,9.00\nc,8.00\nd,7.00\ne,6.00\n",
        encoding="utf-8",
    )

    run_dw(source, output)

    assert read_csv(output) == [
        {"category": "a", "revenue": "10.00", "rank": "1"},
        {"category": "z", "revenue": "10.00", "rank": "2"},
        {"category": "b", "revenue": "9.00", "rank": "3"},
        {"category": "c", "revenue": "8.00", "rank": "4"},
        {"category": "d", "revenue": "7.00", "rank": "5"},
    ]


def test_viz_computes_share_of_input_total(tmp_path):
    source = tmp_path / "top.csv"
    output = tmp_path / "dashboard.csv"
    source.write_text(
        "category,revenue,rank\na,30.00,1\nb,10.00,2\n",
        encoding="utf-8",
    )

    run_viz(source, output)

    assert read_csv(output) == [
        {
            "category": "a",
            "revenue": "30.00",
            "rank": "1",
            "pct_share": "75.00",
        },
        {
            "category": "b",
            "revenue": "10.00",
            "rank": "2",
            "pct_share": "25.00",
        },
    ]
