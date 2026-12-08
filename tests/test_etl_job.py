"""Testes do job ETL (aws-lab/job/etl_job.py) com dados SINTÉTICOS, separados da amostra.

Cada regra de REGRAS_SILVER.md tem ao menos um registro que a viola.
"""
import json
import sys
from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest

from conftest import RAIZ

sys.path.insert(0, str(RAIZ / "aws-lab" / "job"))
import etl_job  # noqa: E402

DIA = 1704067200  # 2024-01-01 00:00:00 UTC

VALIDOS = [
    {"event_id": "e1", "user_id": 1, "product_id": 10, "event_type": "purchase", "price": 10.10, "ts": DIA},
    {"event_id": "e2", "user_id": 2, "product_id": 20, "event_type": "purchase", "price": 5.05, "ts": DIA + 86400},
    {"event_id": "e3", "user_id": 1, "product_id": 10, "event_type": "view", "price": 10.10, "ts": DIA + 60},
    {"event_id": "e4", "user_id": "3", "product_id": "20", "event_type": "add_to_cart", "price": "5.05", "ts": DIA + 120},
]
# (motivo esperado, linha bruta)
INVALIDOS = [
    ("json_invalido", '{"event_id": "x1", "user_id": 1'),
    ("json_invalido", "isto nao e json"),
    ("event_id_nulo", json.dumps({"event_id": None, "user_id": 1, "product_id": 10, "event_type": "view", "price": 1.0, "ts": DIA})),
    ("event_id_nulo", json.dumps({"event_id": "  ", "user_id": 1, "product_id": 10, "event_type": "view", "price": 1.0, "ts": DIA})),
    ("user_id_invalido", json.dumps({"event_id": "x2", "user_id": "abc", "product_id": 10, "event_type": "view", "price": 1.0, "ts": DIA})),
    ("user_id_invalido", json.dumps({"event_id": "x3", "product_id": 10, "event_type": "view", "price": 1.0, "ts": DIA})),
    ("product_id_invalido", json.dumps({"event_id": "x4", "user_id": 1, "product_id": 1.5, "event_type": "view", "price": 1.0, "ts": DIA})),
    ("event_type_fora_do_dominio", json.dumps({"event_id": "x5", "user_id": 1, "product_id": 10, "event_type": "refund", "price": 1.0, "ts": DIA})),
    ("event_type_fora_do_dominio", json.dumps({"event_id": "x6", "user_id": 1, "product_id": 10, "event_type": "VIEW", "price": 1.0, "ts": DIA})),
    ("price_invalido", json.dumps({"event_id": "x7", "user_id": 1, "product_id": 10, "event_type": "purchase", "price": -3.0, "ts": DIA})),
    ("price_invalido", json.dumps({"event_id": "x8", "user_id": 1, "product_id": 10, "event_type": "purchase", "price": 0, "ts": DIA})),
    ("price_invalido", json.dumps({"event_id": "x9", "user_id": 1, "product_id": 10, "event_type": "purchase", "price": "caro", "ts": DIA})),
    ("ts_invalido", json.dumps({"event_id": "x10", "user_id": 1, "product_id": 10, "event_type": "view", "price": 1.0, "ts": None})),
    # viola duas regras: conta só a primeira da ordem (user_id antes de price)
    ("user_id_invalido", json.dumps({"event_id": "x11", "user_id": None, "product_id": 10, "event_type": "view", "price": -1, "ts": DIA})),
]
DUPLICATA = {"event_id": "e1", "user_id": 9, "product_id": 10, "event_type": "purchase", "price": 99.99, "ts": DIA + 999}


@pytest.fixture(scope="module")
def resultado(tmp_path_factory):
    base = tmp_path_factory.mktemp("etl")
    raw = base / "raw"
    raw.mkdir()
    linhas = [json.dumps(e) for e in VALIDOS] + [l for _, l in INVALIDOS] + [json.dumps(DUPLICATA), ""]
    (raw / "events.jsonl").write_text("\r\n".join(linhas) + "\r\n", encoding="utf-8", newline="")
    pd.DataFrame({"product_id": [10, 20], "category": ["livros", "moda"], "brand": ["a", "b"],
                  "price": [10.1, 5.05], "title": ["t1", "t2"]}).to_parquet(raw / "products.parquet", index=False)
    spark = etl_job.criar_sessao("teste-etl")
    resumo = etl_job.executar(spark, str(raw), str(base / "silver"), str(base / "gold"), str(base / "quarentena"))
    return spark, base, resumo


def test_cada_regra_vai_para_a_quarentena_com_o_motivo(resultado):
    spark, base, _ = resultado
    q = [(r["motivo"], r["raw_line"]) for r in spark.read.json(str(base / "quarentena")).collect()]
    esperado = sorted(INVALIDOS + [("duplicata_event_id", json.dumps(DUPLICATA))])
    assert sorted(q) == esperado


def test_todas_as_regras_documentadas_sao_exercitadas():
    motivos = {m for m, _ in INVALIDOS} | {"duplicata_event_id"}
    assert motivos == {n for n, _ in etl_job.REGRAS} | {"duplicata_event_id"}
    doc = (RAIZ / "aws-lab" / "REGRAS_SILVER.md").read_text(encoding="utf-8")
    for m in motivos:
        assert f"`{m}`" in doc, m


def test_silver_tipada_sem_duplicatas_e_particionada(resultado):
    spark, base, resumo = resultado
    df = spark.read.parquet(str(base / "silver" / "events"))
    tipos = dict(df.dtypes)
    assert tipos["user_id"] == "bigint" and tipos["price"] == "decimal(18,2)" and tipos["ts"] == "bigint"
    linhas = {r["event_id"]: r for r in df.collect()}
    assert sorted(linhas) == ["e1", "e2", "e3", "e4"]
    assert linhas["e1"]["price"] == Decimal("10.10") and linhas["e1"]["user_id"] == 1  # 1ª ocorrência por ts
    assert linhas["e4"]["user_id"] == 3
    assert sorted(p.name for p in (base / "silver" / "events").iterdir() if p.name.startswith("mes=")) == ["mes=2024-01"]
    assert sorted(str(r["dt"]) for r in linhas.values()) == ["2024-01-01", "2024-01-01", "2024-01-01", "2024-01-02"]
    assert resumo["raw_linhas"] == len(VALIDOS) + len(INVALIDOS) + 1
    assert resumo["silver_linhas"] == 4


def test_gold_receita_por_categoria_e_demais_tabelas(resultado):
    spark, base, _ = resultado
    g = lambda n: spark.read.parquet(str(base / "gold" / n)).collect()  # noqa: E731
    assert {r["category"]: r["revenue"] for r in g("receita_por_categoria")} == \
        {"livros": Decimal("10.10"), "moda": Decimal("5.05")}
    assert {str(r["dt"]): (r["revenue"], r["purchases"]) for r in g("receita_diaria")} == \
        {"2024-01-01": (Decimal("10.10"), 1), "2024-01-02": (Decimal("5.05"), 1)}
    assert {r["event_type"]: r["events"] for r in g("funil_por_tipo")} == {"purchase": 2, "view": 1, "add_to_cart": 1}


def test_ignora_argumentos_extras_do_glue():
    import argparse  # noqa: F401
    p = etl_job.main.__code__.co_names
    assert "parse_known_args" in p
