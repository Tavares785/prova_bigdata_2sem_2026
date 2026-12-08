"""Testes de ponta a ponta do estágio stream pelo run.sh."""
import json
import os
import subprocess
from collections import Counter
from pathlib import Path

from conftest import AMOSTRA, RUN_SH

EVENTOS = AMOSTRA / "events.jsonl"


def esperado_independente(caminho):
    contador = Counter()
    for linha in Path(caminho).read_bytes().decode("utf-8").splitlines():
        if linha.strip():
            contador[json.loads(linha)["event_type"]] += 1
    return (
        "event_type,count\n"
        + "".join(
            f"{tipo},{quantidade}\n"
            for tipo, quantidade in sorted(contador.items())
        )
    ).encode("utf-8")


def rodar(*args, cwd=None):
    ambiente = os.environ.copy()
    ambiente["SPARK_LOCAL_IP"] = "127.0.0.1"
    return subprocess.run(
        ["bash", str(RUN_SH), "stream", *map(str, args)],
        cwd=cwd,
        env=ambiente,
        capture_output=True,
        text=True,
        timeout=180,
    )


def criar_eventos(caminho, tipos, terminador="\n"):
    linhas = [
        json.dumps({"event_id": f"evt-{i}", "event_type": tipo})
        for i, tipo in enumerate(tipos)
    ]
    caminho.write_bytes(terminador.join(linhas).encode("utf-8"))
    return caminho


def test_run_sh_amostra_igual_ao_counter_independente(tmp_path):
    saida = tmp_path / "event_counts.csv"

    resultado = rodar("--input", EVENTOS, "--output", saida)

    assert resultado.returncode == 0, resultado.stderr
    assert saida.read_bytes() == esperado_independente(EVENTOS)


def test_run_sh_aceita_diretorio_com_events_jsonl(tmp_path):
    dados = tmp_path / "dados"
    dados.mkdir()
    entrada = criar_eventos(
        dados / "events.jsonl",
        ["view", "purchase", "view", "add_to_cart"],
    )
    saida = tmp_path / "event_counts.csv"

    resultado = rodar("--input", dados, "--output", saida)

    assert resultado.returncode == 0, resultado.stderr
    assert saida.read_bytes() == esperado_independente(entrada)


def test_run_sh_crlf_e_lf_produzem_mesmo_csv(tmp_path):
    tipos = ["view", "purchase", "view", "add_to_cart"]
    lf = criar_eventos(tmp_path / "lf.jsonl", tipos, "\n")
    crlf = criar_eventos(tmp_path / "crlf.jsonl", tipos, "\r\n")
    saida_lf = tmp_path / "lf.csv"
    saida_crlf = tmp_path / "crlf.csv"

    resultado_lf = rodar("--input", lf, "--output", saida_lf)
    resultado_crlf = rodar("--input", crlf, "--output", saida_crlf)

    assert resultado_lf.returncode == 0, resultado_lf.stderr
    assert resultado_crlf.returncode == 0, resultado_crlf.stderr
    assert saida_lf.read_bytes() == saida_crlf.read_bytes()


def test_run_sh_grava_um_unico_arquivo_sem_temporarios(tmp_path):
    diretorio = tmp_path / "saida"
    saida = diretorio / "event_counts.csv"

    resultado = rodar("--input", EVENTOS, "--output", saida)

    assert resultado.returncode == 0, resultado.stderr
    assert [arquivo.name for arquivo in diretorio.iterdir()] == [
        "event_counts.csv"
    ]


def test_run_sh_entrada_inexistente_retorna_3_sem_saida(tmp_path):
    saida = tmp_path / "event_counts.csv"

    resultado = rodar(
        "--input",
        tmp_path / "nao-existe.jsonl",
        "--output",
        saida,
    )

    assert resultado.returncode == 3
    assert not saida.exists()


def test_run_sh_diretorio_sem_events_retorna_3(tmp_path):
    dados = tmp_path / "vazio"
    dados.mkdir()
    saida = tmp_path / "event_counts.csv"

    resultado = rodar("--input", dados, "--output", saida)

    assert resultado.returncode == 3
    assert not saida.exists()