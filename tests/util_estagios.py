"""Auxiliares dos testes dos estágios (cálculos independentes sobre a amostra)."""
import csv
import json
import subprocess
from pathlib import Path

from conftest import AMOSTRA, RUN_SH


def rodar(estagio, entrada, saida=None, extra=(), cwd=None, timeout=300):
    cmd = [str(RUN_SH), estagio, "--input", str(entrada)]
    if saida is not None:
        cmd += ["--output", str(saida)]
    cmd += list(extra)
    return subprocess.run(cmd, capture_output=True, text=True, cwd=cwd, timeout=timeout)


def linhas_json(nome):
    texto = (AMOSTRA / nome).read_bytes().decode("utf-8")
    return [json.loads(l) for l in texto.splitlines() if l.strip()]


def produtos():
    return json.loads((AMOSTRA / "products.json").read_bytes().decode("utf-8"))


def ler_csv(caminho):
    texto = Path(caminho).read_bytes().decode("utf-8")
    return list(csv.reader(texto.splitlines()))


def bytes_saida(caminho):
    return Path(caminho).read_bytes()