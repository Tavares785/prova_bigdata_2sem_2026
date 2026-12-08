import json
import os
import subprocess
from collections import Counter
from pathlib import Path

from conftest import AMOSTRA, RUN_SH


PRODUTOS = AMOSTRA / "products.json"


def esperado_independente(caminho):
    dados = json.loads(Path(caminho).read_bytes().decode("utf-8"))
    contador = Counter(produto["category"] for produto in dados)
    esperado = {categoria: contador[categoria] for categoria in sorted(contador)}
    return (
        json.dumps(esperado, sort_keys=True, ensure_ascii=False, indent=2)
        + "\n"
    ).encode("utf-8")


def rodar(*args):
    ambiente = os.environ.copy()
    ambiente["SPARK_LOCAL_IP"] = "127.0.0.1"
    return subprocess.run(
        ["bash", str(RUN_SH), "nosql", *map(str, args)],
        cwd=RUN_SH.parent,
        env=ambiente,
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_run_sh_amostra_igual_a_contagem_independente(tmp_path):
    saida = tmp_path / "catalog_query.json"

    resultado = rodar("--input", PRODUTOS, "--output", saida)

    assert resultado.returncode == 0, resultado.stderr
    assert saida.read_bytes() == esperado_independente(PRODUTOS)


def test_run_sh_aceita_diretorio_com_products_json(tmp_path):
    dados = tmp_path / "dados"
    dados.mkdir()
    entrada = dados / "products.json"
    entrada.write_bytes(PRODUTOS.read_bytes())
    saida = tmp_path / "catalog_query.json"

    resultado = rodar("--input", dados, "--output", saida)

    assert resultado.returncode == 0, resultado.stderr
    assert saida.read_bytes() == esperado_independente(entrada)


def test_run_sh_grava_um_unico_arquivo_sem_temporarios(tmp_path):
    diretorio = tmp_path / "saida"
    saida = diretorio / "catalog_query.json"

    resultado = rodar("--input", PRODUTOS, "--output", saida)

    assert resultado.returncode == 0, resultado.stderr
    assert [arquivo.name for arquivo in diretorio.iterdir()] == [
        "catalog_query.json"
    ]


def test_run_sh_entrada_inexistente_retorna_3_sem_saida(tmp_path):
    saida = tmp_path / "catalog_query.json"

    resultado = rodar(
        "--input",
        tmp_path / "nao-existe.json",
        "--output",
        saida,
    )

    assert resultado.returncode == 3
    assert not saida.exists()