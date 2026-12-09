"""Estágio pipeline e a interface run.sh."""

import json
import os
import subprocess
from pathlib import Path

import pandas as pd
import pytest

from conftest import RUN_SH
from mercadofacil.estagios import pipeline

CHAVES = {
    "event_counts",
    "products_por_categoria",
    "usuarios_com_receita",
    "categorias_ranqueadas",
    "top_category",
    "ml_accuracy",
    "sentiment_counts",
}


def test_resumo_a_partir_das_saidas(saidas_amostra):
    resumo = pipeline.montar_resumo(saidas_amostra)
    assert set(resumo) == CHAVES
    assert isinstance(resumo["usuarios_com_receita"], int)
    assert isinstance(resumo["ml_accuracy"], float)
    assert set(resumo["sentiment_counts"]) == {"neg", "neu", "pos"}

    top = pd.read_csv(saidas_amostra / "top_categories.csv")
    assert resumo["categorias_ranqueadas"] == list(top["category"])
    assert resumo["top_category"] == top["category"].iloc[0]
    assert resumo["usuarios_com_receita"] == len(pd.read_csv(saidas_amostra / "revenue_by_user.csv"))


def test_sentiment_counts_sempre_com_3_chaves(tmp_path, saidas_amostra):
    for arquivo in saidas_amostra.iterdir():
        (tmp_path / arquivo.name).write_bytes(arquivo.read_bytes())
    (tmp_path / "sentiment.csv").write_text("review_id,tokens,sentiment\nr1,2,pos\n", encoding="utf-8")
    assert pipeline.montar_resumo(tmp_path)["sentiment_counts"] == {"neg": 0, "neu": 0, "pos": 1}


# --- run.sh (subprocesso, como a correção) ----------------------------------


def _rodar(*args, cwd="/"):
    return subprocess.run([str(RUN_SH), *map(str, args)], cwd=cwd, capture_output=True, text=True, timeout=300)


def test_run_sh_estagio_desconhecido_falha(tmp_path):
    assert _rodar("inexistente", "--input", tmp_path, "--output", tmp_path / "x").returncode != 0


def test_run_sh_entrada_inexistente_falha(tmp_path):
    r = _rodar("nlp", "--input", tmp_path / "nao_existe.jsonl", "--output", tmp_path / "x.csv")
    assert r.returncode != 0
    assert not (tmp_path / "x.csv").exists()


def test_run_sh_entrada_invalida_falha(tmp_path):
    ruim = tmp_path / "reviews.jsonl"
    ruim.write_text("isto não é json\n", encoding="utf-8")
    assert _rodar("nlp", "--input", ruim, "--output", tmp_path / "x.csv").returncode != 0


def test_run_sh_funciona_de_outro_diretorio(amostra, tmp_path):
    saida = tmp_path / "sub" / "wordcount.csv"
    r = _rodar("wordcount", "--input", amostra / "titles.txt", "--output", saida, cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    assert saida.read_text(encoding="utf-8").startswith("word,count\n")


@pytest.mark.lento
def test_run_sh_pipeline_completo(amostra, tmp_path, saidas_amostra):
    saida = tmp_path / "pipeline_summary.json"
    r = _rodar("pipeline", "--input", amostra, "--output", saida, cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    resumo = json.loads(saida.read_text(encoding="utf-8"))
    assert resumo == pipeline.montar_resumo(saidas_amostra)
    # Nada de lixo do Spark no diretório corrente.
    assert not any(p.name.startswith(("spark-warehouse", "metastore_db")) for p in Path(tmp_path).iterdir())
    assert os.listdir(tmp_path) == ["pipeline_summary.json"]
