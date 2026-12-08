"""Testes do ambiente (Fase 3): Python 3.10, JDK 17, versoes pinadas e Spark local.

Devem rodar dentro do container construido a partir do Dockerfile.
"""
import importlib.metadata
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import AMOSTRA, RAIZ


def _pins():
    pins = {}
    for linha in (RAIZ / "requirements.txt").read_text(encoding="utf-8").splitlines():
        m = re.match(r"^([A-Za-z0-9_.\-]+)==([^\s#]+)", linha.strip())
        if m:
            pins[m.group(1)] = m.group(2)
    return pins


def test_python_3_10():
    assert sys.version_info[:2] == (3, 10), sys.version


def test_java_17():
    r = subprocess.run(["java", "-version"], capture_output=True, text=True)
    assert r.returncode == 0
    assert '"17.' in (r.stderr + r.stdout), r.stderr


def test_javac_17_presente():
    r = subprocess.run(["javac", "-version"], capture_output=True, text=True)
    assert r.returncode == 0
    assert "javac 17" in (r.stdout + r.stderr)


def test_java_home_aponta_para_jdk_17():
    java_home = Path(os.environ.get("JAVA_HOME", ""))
    assert java_home.is_dir(), "JAVA_HOME deve apontar para um diretorio existente"
    assert (java_home / "bin" / "java").exists()
    assert (java_home / "bin" / "javac").exists()


def test_ps_disponivel_para_o_pyspark():
    r = subprocess.run(["ps", "--version"], capture_output=True, text=True)
    assert r.returncode == 0


def test_requirements_tem_as_bibliotecas_esperadas():
    esperado = {"pyspark", "pytest", "hypothesis", "numpy", "pandas", "pyarrow", "scikit-learn"}
    assert esperado <= {p.lower() for p in _pins()}


@pytest.mark.parametrize("pacote, versao", sorted(_pins().items()))
def test_versoes_instaladas_batem_com_requirements(pacote, versao):
    assert importlib.metadata.version(pacote) == versao


def test_amostra_legivel_sem_alterar():
    """Le (somente leitura) os Parquet da amostra com pyarrow."""
    import pyarrow.parquet as pq

    eventos = pq.read_table(AMOSTRA / "events.parquet")
    assert eventos.num_rows == 60
    assert eventos.column_names == ["event_id", "user_id", "product_id", "event_type", "price", "ts"]
    produtos = pq.read_table(AMOSTRA / "products.parquet")
    assert produtos.column_names == ["product_id", "category", "brand", "price", "title"]


def test_spark_local_inicia_e_executa_job_com_workers_python():
    from mercadofacil.spark_utils import criar_sessao

    sessao = criar_sessao("teste-ambiente")
    try:
        assert sessao.range(10).count() == 10
        soma = sessao.sparkContext.parallelize(range(5)).map(lambda x: x * 2).sum()
        assert soma == 20
        assert sessao.version == "3.5.1"
    finally:
        sessao.stop()


def test_spark_context_sem_sessao_inicia():
    from mercadofacil.spark_utils import criar_contexto

    contexto = criar_contexto("teste-contexto")
    try:
        assert contexto.parallelize([1, 2, 3, 4]).filter(lambda x: x % 2 == 0).collect() == [2, 4]
    finally:
        contexto.stop()
