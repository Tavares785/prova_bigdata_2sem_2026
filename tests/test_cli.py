"""Testes do esqueleto da CLI e do run.sh (Fase 3).

Cobrem: estagio desconhecido, argumentos ausentes ou invalidos, entrada
inexistente, execucao a partir de outro diretorio e codigos de saida.
Os testes de "estagio ainda nao implementado" valem so enquanto o modulo
do estagio nao existe; na Fase 4 eles se desativam sozinhos.
"""
import importlib.util
import os
import subprocess
from pathlib import Path

import pytest

from conftest import ESTAGIOS, RUN_SH

NAO_API = [e for e in ESTAGIOS if e != "api"]


def rodar(*args, cwd=None):
    """Executa o run.sh via bash (nao depende do bit de execucao)."""
    return subprocess.run(
        ["bash", str(RUN_SH), *map(str, args)],
        cwd=cwd, capture_output=True, text=True, timeout=120,
    )


def estagio_implementado(nome: str) -> bool:
    return importlib.util.find_spec(f"mercadofacil.stages.{nome}") is not None


@pytest.fixture()
def entrada(tmp_path: Path) -> Path:
    arquivo = tmp_path / "entrada.txt"
    arquivo.write_text("a b c\n", encoding="utf-8")
    return arquivo


def test_run_sh_existe_e_tem_shebang_e_lf():
    dados = RUN_SH.read_bytes()
    assert dados.startswith(b"#!/usr/bin/env bash\n")
    assert b"\r" not in dados, "run.sh deve usar fim de linha LF"


def test_sintaxe_bash_valida():
    r = subprocess.run(["bash", "-n", str(RUN_SH)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


@pytest.mark.skipif(not os.access(RUN_SH, os.X_OK), reason="bit de execucao ausente neste ambiente")
def test_run_sh_executavel_direto(tmp_path):
    r = subprocess.run([str(RUN_SH)], cwd=tmp_path, capture_output=True, text=True)
    assert r.returncode == 2


def test_sem_argumentos_retorna_2():
    r = rodar()
    assert r.returncode == 2
    assert "estagio" in r.stderr.lower()


def test_estagio_desconhecido_retorna_2(entrada, tmp_path):
    r = rodar("inexistente", "--input", entrada, "--output", tmp_path / "s.csv")
    assert r.returncode == 2
    assert "inexistente" in r.stderr


@pytest.mark.parametrize("estagio", NAO_API)
def test_sem_input_retorna_2(estagio, tmp_path):
    r = rodar(estagio, "--output", tmp_path / "s.csv")
    assert r.returncode == 2
    assert "--input" in r.stderr


@pytest.mark.parametrize("estagio", NAO_API)
def test_sem_output_retorna_2(estagio, entrada):
    r = rodar(estagio, "--input", entrada)
    assert r.returncode == 2
    assert "--output" in r.stderr


@pytest.mark.parametrize("estagio", NAO_API)
def test_entrada_inexistente_retorna_3(estagio, tmp_path):
    r = rodar(estagio, "--input", tmp_path / "nao_existe.txt", "--output", tmp_path / "s.csv")
    assert r.returncode == 3
    assert "inexistente" in r.stderr
    assert not (tmp_path / "s.csv").exists()


def test_input_vazio_retorna_2(tmp_path):
    r = rodar("wordcount", "--input", "", "--output", tmp_path / "s.csv")
    assert r.returncode == 2


def test_output_diretorio_retorna_2(entrada, tmp_path):
    r = rodar("wordcount", "--input", entrada, "--output", tmp_path)
    assert r.returncode == 2
    assert "diretorio" in r.stderr


def test_abreviacao_de_opcao_nao_e_aceita(entrada, tmp_path):
    r = rodar("wordcount", "--inp", entrada, "--output", tmp_path / "s.csv")
    assert r.returncode == 2


def test_api_sem_input_retorna_2():
    r = rodar("api")
    assert r.returncode == 2


def test_api_entrada_inexistente_retorna_3(tmp_path):
    r = rodar("api", "--input", tmp_path / "nao_existe")
    assert r.returncode == 3


def test_api_nao_aceita_output(tmp_path):
    r = rodar("api", "--input", tmp_path, "--output", tmp_path / "s.json")
    assert r.returncode == 2


@pytest.mark.parametrize("porta", ["abc", "0", "70000", "-1", ""])
def test_api_porta_invalida_retorna_2(porta, tmp_path):
    r = rodar("api", "--input", tmp_path, "--port", porta)
    assert r.returncode == 2


@pytest.mark.parametrize("estagio", NAO_API)
def test_estagio_nao_implementado_falha_com_mensagem(estagio, entrada, tmp_path):
    if estagio_implementado(estagio):
        pytest.skip("estagio ja implementado")
    saida = tmp_path / "saida" / "s.csv"
    r = rodar(estagio, "--input", entrada, "--output", saida)
    assert r.returncode == 1
    assert "nao esta implementado" in r.stderr
    assert not saida.exists(), "nenhuma saida pode ser fabricada por estagio inexistente"


def test_api_nao_implementado_falha_com_mensagem(tmp_path):
    if estagio_implementado("api"):
        pytest.skip("estagio ja implementado")
    r = rodar("api", "--input", tmp_path, "--port", "8123")
    assert r.returncode == 1
    assert "nao esta implementado" in r.stderr


def test_executa_de_outro_diretorio_com_caminhos_relativos(tmp_path):
    """RT-08: o run.sh nao muda o cwd; caminhos relativos do chamador continuam validos."""
    (tmp_path / "dados").mkdir()
    (tmp_path / "dados" / "titles.txt").write_text("x y\n", encoding="utf-8")
    r = rodar("wordcount", "--input", "dados/titles.txt", "--output", "saida/wc.csv", cwd=tmp_path)
    assert r.returncode not in (2, 3), r.stderr  # entrada foi encontrada (nao e erro de caminho)
    r2 = rodar("wordcount", "--input", "dados/nao_existe.txt", "--output", "saida/wc.csv", cwd=tmp_path)
    assert r2.returncode == 3


def test_diretorio_de_trabalho_do_chamador_nao_e_alterado(tmp_path):
    marcador = tmp_path / "marcador.txt"
    marcador.write_text("ok", encoding="utf-8")
    r = rodar("wordcount", "--input", "marcador.txt", "--output", "out.csv", cwd=tmp_path)
    assert r.returncode != 3  # 'marcador.txt' so e resolvido se o cwd for o do chamador
