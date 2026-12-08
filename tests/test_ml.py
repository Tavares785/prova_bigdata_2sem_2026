"""Testes do estágio ml."""
import json

import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier

from conftest import AMOSTRA
from mercadofacil.stages import ml
from util_estagios import rodar


def esperado():
    df = pd.read_parquet(AMOSTRA / "features.parquet")
    X = df[["price", "price_ratio", "user_bucket"]]
    a, b, c, d = train_test_split(X, df["converteu"], test_size=0.3, random_state=42, shuffle=True)
    m = DecisionTreeClassifier(random_state=42).fit(a, c)
    return round(float((m.predict(b) == d).mean()), 4)


def test_configuracao_exata():
    assert ml.FEATURES == ["price", "price_ratio", "user_bucket"]
    assert ml.ROTULO == "converteu"
    assert "event_type_idx" not in ml.FEATURES


def test_accuracy_igual_ao_calculo_independente_e_reproduzivel(tmp_path):
    saidas = []
    for i in range(2):
        s = tmp_path / f"m{i}.json"
        r = rodar("ml", AMOSTRA / "features.parquet", s)
        assert r.returncode == 0, r.stderr
        saidas.append(s.read_bytes())
    assert saidas[0] == saidas[1]
    obj = json.loads(saidas[0])
    assert list(obj) == ["accuracy"]
    assert obj["accuracy"] == esperado()
    assert 0.0 <= obj["accuracy"] <= 1.0
    assert round(obj["accuracy"], 4) == obj["accuracy"]


def test_teste_tem_18_linhas_na_amostra():
    df = pd.read_parquet(AMOSTRA / "features.parquet")
    assert len(df) == 60
    _, b = train_test_split(df, test_size=0.3, random_state=42, shuffle=True)
    assert len(b) == 18


def test_aceita_diretorio(tmp_path):
    assert rodar("ml", AMOSTRA, tmp_path / "m.json").returncode == 0