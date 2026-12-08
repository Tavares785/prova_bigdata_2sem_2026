"""Testes do estágio sql."""
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

import pandas as pd

from conftest import AMOSTRA
from mercadofacil.stages import sql
from util_estagios import ler_csv, rodar


def esperado():
    ev = pd.read_parquet(AMOSTRA / "events.parquet")
    pr = pd.read_parquet(AMOSTRA / "products.parquet")
    cat = dict(zip(pr["product_id"], pr["category"]))
    soma = defaultdict(Decimal)
    for _, e in ev[ev["event_type"] == "purchase"].iterrows():
        soma[cat[e["product_id"]]] += Decimal(str(e["price"]))
    return sorted(soma.items())


def test_receita_por_categoria_igual_ao_decimal_independente():
    assert [(c, r) for c, r in sql.receita_por_categoria(AMOSTRA)] == esperado()


def test_cli_csv_formato_e_ordem(tmp_path):
    saida = tmp_path / "revenue_by_category.csv"
    r = rodar("sql", AMOSTRA, saida)
    assert r.returncode == 0, r.stderr
    linhas = ler_csv(saida)
    assert linhas[0] == ["category", "revenue"]
    assert [(c, v) for c, v in linhas[1:]] == [(c, f"{v:.2f}") for c, v in esperado()]
    assert [c for c, _ in linhas[1:]] == sorted(c for c, _ in linhas[1:])


def test_consulta_sql_no_codigo():
    assert "spark.sql(" in Path(sql.__file__).read_text(encoding="utf-8")
    assert "JOIN" in sql.CONSULTA and "GROUP BY" in sql.CONSULTA and "'purchase'" in sql.CONSULTA


def test_diretorio_sem_parquet_codigo_3(tmp_path):
    assert rodar("sql", tmp_path, tmp_path / "o.csv").returncode == 3


def test_entrada_arquivo_em_vez_de_diretorio_codigo_3(tmp_path):
    assert rodar("sql", AMOSTRA / "events.parquet", tmp_path / "o.csv").returncode == 3