"""Regras dos estágios Spark: stream, rdd e sql."""

import inspect
import json

import pandas as pd

from mercadofacil.estagios import rdd, sql, stream


def _gravar_jsonl(caminho, eventos):
    caminho.write_text("".join(json.dumps(e) + "\n" for e in eventos), encoding="utf-8")


EVENTOS = [
    {"event_id": "e1", "user_id": 10, "product_id": 1, "event_type": "purchase", "price": 10.01, "ts": 1},
    {"event_id": "e2", "user_id": 9, "product_id": 2, "event_type": "purchase", "price": 1.10, "ts": 2},
    {"event_id": "e3", "user_id": 10, "product_id": 2, "event_type": "purchase", "price": 2.20, "ts": 3},
    {"event_id": "e4", "user_id": 2, "product_id": 1, "event_type": "view", "price": 99.0, "ts": 4},
    {"event_id": "e5", "user_id": 100, "product_id": 1, "event_type": "add_to_cart", "price": 5.0, "ts": 5},
]


# --- stream -----------------------------------------------------------------


def test_stream_conta_em_varios_microlotes(spark, tmp_path):
    entrada = tmp_path / "events.jsonl"
    _gravar_jsonl(entrada, EVENTOS * 9)  # 45 linhas -> 3 micro-arquivos de 20
    chegada = tmp_path / "chegada"
    assert stream.fatiar_em_microlotes(entrada, chegada, 20) == 3
    contagem = stream.contar_em_fluxo(spark, chegada, tmp_path / "ckpt")
    assert contagem == {"purchase": 27, "view": 9, "add_to_cart": 9}


def test_stream_usa_readstream():
    codigo = inspect.getsource(stream)
    assert "readStream" in codigo and "writeStream" in codigo


def test_stream_amostra_confere_com_pandas(amostra, saidas_amostra):
    eventos = pd.read_json(amostra / "events.jsonl", lines=True)
    esperado = eventos.groupby("event_type").size().sort_index()
    obtido = pd.read_csv(saidas_amostra / "event_counts.csv")
    assert list(obtido.columns) == ["event_type", "count"]
    assert list(obtido["event_type"]) == list(esperado.index)
    assert list(obtido["count"]) == list(esperado.values)


# --- rdd --------------------------------------------------------------------


def test_rdd_soma_compras_e_ordena_por_user_id_numerico(spark, tmp_path):
    entrada = tmp_path / "events.jsonl"
    _gravar_jsonl(entrada, EVENTOS)
    saida = tmp_path / "revenue_by_user.csv"
    rdd.executar(entrada, saida)
    # 9 < 10 numericamente (como texto "10" < "9"); 2 e 100 não compraram.
    assert saida.read_text(encoding="utf-8") == "user_id,revenue\n9,1.10\n10,12.21\n"


def test_rdd_nao_usa_dataframe():
    codigo = inspect.getsource(rdd)
    for proibido in ("DataFrame", "spark.read", ".toDF", "createDataFrame", "spark.sql"):
        assert proibido not in codigo


def test_rdd_amostra_confere_com_pandas(amostra, saidas_amostra):
    eventos = pd.read_json(amostra / "events.jsonl", lines=True)
    compras = eventos[eventos["event_type"] == "purchase"]
    esperado = compras.groupby("user_id")["price"].sum().sort_index()
    obtido = pd.read_csv(saidas_amostra / "revenue_by_user.csv", dtype=str)
    assert list(obtido["user_id"]) == [str(u) for u in esperado.index]
    assert list(obtido["revenue"]) == [f"{v:.2f}" for v in esperado.values]


# --- sql --------------------------------------------------------------------


def test_sql_join_filtro_e_ordem(spark, tmp_path):
    pd.DataFrame(EVENTOS).to_parquet(tmp_path / "events.parquet", index=False)
    pd.DataFrame(
        [
            {"product_id": 1, "category": "zeta", "brand": "b", "price": 1.0, "title": "t"},
            {"product_id": 2, "category": "alfa", "brand": "b", "price": 1.0, "title": "t"},
            {"product_id": 3, "category": "sem_compra", "brand": "b", "price": 1.0, "title": "t"},
        ]
    ).to_parquet(tmp_path / "products.parquet", index=False)
    saida = tmp_path / "revenue_by_category.csv"
    sql.executar(tmp_path, saida)
    assert saida.read_text(encoding="utf-8") == "category,revenue\nalfa,3.30\nzeta,10.01\n"


def test_sql_usa_spark_sql():
    codigo = inspect.getsource(sql)
    assert "spark.sql(" in codigo and "GROUP BY" in codigo


def test_sql_amostra_confere_com_pandas(amostra, saidas_amostra):
    eventos = pd.read_parquet(amostra / "events.parquet")
    produtos = pd.read_parquet(amostra / "products.parquet")
    juntos = eventos[eventos["event_type"] == "purchase"].merge(produtos[["product_id", "category"]], on="product_id")
    esperado = juntos.groupby("category")["price"].sum().sort_index()
    obtido = pd.read_csv(saidas_amostra / "revenue_by_category.csv", dtype=str)
    assert list(obtido["category"]) == list(esperado.index)
    assert list(obtido["revenue"]) == [f"{v:.2f}" for v in esperado.values]
