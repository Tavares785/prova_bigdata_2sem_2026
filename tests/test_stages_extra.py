import csv
import json
from pathlib import Path

from mercadofacil.stages.dw import executar as executar_dw
from mercadofacil.stages.nlp import executar as executar_nlp
from mercadofacil.stages.viz import executar as executar_viz


def test_nlp(tmp_path):
    entrada = tmp_path / "reviews.jsonl"
    entrada.write_text('{"review_id":2,"text":"excelente otima"}\n{"review_id":1,"text":"ruim pessimo"}\n', encoding="utf-8")
    saida = tmp_path / "sentiment.csv"
    executar_nlp(entrada, saida, {})
    rows = list(csv.DictReader(saida.open(encoding="utf-8")))
    assert rows == [{"review_id":"1","tokens":"2","sentiment":"neg"},{"review_id":"2","tokens":"2","sentiment":"pos"}]


def test_dw_tie_and_limit(tmp_path):
    entrada = tmp_path / "revenue_by_category.csv"
    entrada.write_text("category,revenue\nz,10.00\na,10.00\nb,5.00\n", encoding="utf-8")
    saida = tmp_path / "top_categories.csv"
    executar_dw(entrada, saida, {})
    rows = list(csv.DictReader(saida.open(encoding="utf-8")))
    assert [(r["category"], r["rank"]) for r in rows] == [("a","1"),("z","2"),("b","3")]


def test_viz(tmp_path):
    entrada = tmp_path / "top_categories.csv"
    entrada.write_text("category,revenue,rank\na,75.00,1\nb,25.00,2\n", encoding="utf-8")
    saida = tmp_path / "dashboard_dataset.csv"
    executar_viz(entrada, saida, {})
    rows = list(csv.DictReader(saida.open(encoding="utf-8")))
    assert rows[0]["pct_share"] == "75.00"
    assert rows[1]["pct_share"] == "25.00"
