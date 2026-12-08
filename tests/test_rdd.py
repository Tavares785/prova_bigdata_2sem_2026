"""Testes do estágio rdd."""
import ast
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

from conftest import AMOSTRA
from mercadofacil.stages import rdd
from util_estagios import bytes_saida, ler_csv, linhas_json, rodar


def esperado():
    soma = defaultdict(Decimal)
    for e in linhas_json("events.jsonl"):
        if e["event_type"] == "purchase":
            soma[e["user_id"]] += Decimal(str(e["price"]))
    return sorted(soma.items())


def test_receita_por_usuario_igual_ao_calculo_independente():
    assert [(u, r) for u, r in rdd.receita_por_usuario(AMOSTRA / "events.jsonl")] == esperado()


def test_cli_csv_com_2_casas_e_somente_compradores(tmp_path):
    saida = tmp_path / "revenue_by_user.csv"
    r = rodar("rdd", AMOSTRA / "events.jsonl", saida)
    assert r.returncode == 0, r.stderr
    linhas = ler_csv(saida)
    assert linhas[0] == ["user_id", "revenue"]
    assert [(int(u), v) for u, v in linhas[1:]] == [(u, f"{rev:.2f}") for u, rev in esperado()]
    assert all(len(v.split(".")[1]) == 2 for _, v in linhas[1:])
    assert b"\r" not in bytes_saida(saida)


def test_ordem_numerica_de_user_id(tmp_path):
    ev = tmp_path / "events.jsonl"
    linhas = [
        '{"event_id":"a","user_id":1036,"product_id":1,"event_type":"purchase","price":1.10,"ts":1}',
        '{"event_id":"b","user_id":999,"product_id":1,"event_type":"purchase","price":2.20,"ts":2}',
        '{"event_id":"c","user_id":999,"product_id":1,"event_type":"purchase","price":0.10,"ts":3}',
        '{"event_id":"d","user_id":5,"product_id":1,"event_type":"view","price":9.99,"ts":4}',
    ]
    ev.write_text("\r\n".join(linhas) + "\r\n", encoding="utf-8", newline="")
    saida = tmp_path / "o.csv"
    assert rodar("rdd", ev, saida).returncode == 0
    assert ler_csv(saida) == [["user_id", "revenue"], ["999", "2.30"], ["1036", "1.10"]]


def test_modulo_nao_importa_pyspark_sql_nem_sparksession():
    fonte = Path(rdd.__file__).read_text(encoding="utf-8")
    arvore = ast.parse(fonte)
    for no in ast.walk(arvore):
        if isinstance(no, ast.ImportFrom):
            assert not (no.module or "").startswith("pyspark.sql")
        if isinstance(no, ast.Import):
            assert not any(a.name.startswith("pyspark.sql") for a in no.names)
    assert "SparkSession" not in fonte.replace("sem ``SparkSession``", "").replace("nem cria ``SparkSession``", "")
    assert "reduceByKey" in fonte and "collect()" in fonte