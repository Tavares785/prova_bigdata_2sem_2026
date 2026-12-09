"""Regras dos estágios ml, dw e viz."""

import json

import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier

from mercadofacil.estagios import dw, ml, viz

# --- ml ---------------------------------------------------------------------


def test_ml_nao_usa_event_type_idx():
    assert ml.FEATURES == ["price", "price_ratio", "user_bucket"]
    assert "event_type_idx" not in ml.FEATURES


def test_ml_amostra_confere_com_sklearn_direto(amostra, saidas_amostra):
    dados = pd.read_parquet(amostra / "features.parquet")
    X, y = dados[["price", "price_ratio", "user_bucket"]], dados["converteu"]
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.3, random_state=42, shuffle=True)
    modelo = DecisionTreeClassifier(random_state=42).fit(X_tr, y_tr)
    esperado = round(float((modelo.predict(X_te) == y_te).mean()), 4)

    obtido = json.loads((saidas_amostra / "ml_metrics.json").read_text(encoding="utf-8"))
    assert list(obtido) == ["accuracy"]
    assert isinstance(obtido["accuracy"], float)
    assert obtido["accuracy"] == esperado


# --- dw ---------------------------------------------------------------------


def test_dw_top5_com_desempate_por_categoria():
    receitas = [("f", 1.0), ("b", 5.0), ("a", 5.0), ("c", 3.0), ("d", 2.0), ("e", 2.0)]
    assert dw.ranquear(receitas) == [
        ("a", 5.0, 1),
        ("b", 5.0, 2),
        ("c", 3.0, 3),
        ("d", 2.0, 4),
        ("e", 2.0, 5),
    ]


def test_dw_menos_de_5_categorias(tmp_path):
    entrada = tmp_path / "revenue_by_category.csv"
    entrada.write_text("category,revenue\nx,1.5\ny,10.00\n", encoding="utf-8")
    saida = tmp_path / "top_categories.csv"
    dw.executar(entrada, saida)
    assert saida.read_text(encoding="utf-8") == "category,revenue,rank\ny,10.00,1\nx,1.50,2\n"


def test_dw_amostra_confere_com_pandas(saidas_amostra):
    receitas = pd.read_csv(saidas_amostra / "revenue_by_category.csv")
    esperado = receitas.sort_values(["revenue", "category"], ascending=[False, True]).head(5)
    obtido = pd.read_csv(saidas_amostra / "top_categories.csv")
    assert list(obtido.columns) == ["category", "revenue", "rank"]
    assert list(obtido["category"]) == list(esperado["category"])
    assert list(obtido["rank"]) == list(range(1, len(esperado) + 1))


# --- viz --------------------------------------------------------------------


def test_viz_participacao_sobre_o_total_do_arquivo(tmp_path):
    entrada = tmp_path / "top_categories.csv"
    entrada.write_text("category,revenue,rank\nb,1.00,2\na,3.00,1\n", encoding="utf-8")
    saida = tmp_path / "dashboard_dataset.csv"
    viz.executar(entrada, saida)
    assert saida.read_text(encoding="utf-8") == (
        "category,revenue,rank,pct_share\na,3.00,1,75.00\nb,1.00,2,25.00\n"
    )


def test_viz_amostra_confere_com_pandas(saidas_amostra):
    top = pd.read_csv(saidas_amostra / "top_categories.csv")
    esperado = [f"{v:.2f}" for v in top["revenue"] / top["revenue"].sum() * 100]
    obtido = pd.read_csv(saidas_amostra / "dashboard_dataset.csv", dtype=str)
    assert list(obtido.columns) == ["category", "revenue", "rank", "pct_share"]
    assert list(obtido["pct_share"]) == esperado
