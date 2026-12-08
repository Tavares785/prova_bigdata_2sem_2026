"""Testes do estágio stream."""
import ast
from collections import Counter
from pathlib import Path

from conftest import AMOSTRA
from mercadofacil.stages import stream
from util_estagios import bytes_saida, ler_csv, linhas_json, rodar


def esperado():
    return Counter(e["event_type"] for e in linhas_json("events.jsonl"))


def test_contagem_em_fluxo_igual_ao_counter_e_e_streaming():
    linhas = (AMOSTRA / "events.jsonl").read_bytes().decode("utf-8").splitlines()
    contagens, info = stream.contar_em_fluxo(linhas)
    assert contagens == dict(esperado())
    assert info["isStreaming"] is True
    assert info["micro_batches"] >= 2
    assert info["lotes"] == 6


def test_lotes_dividem_as_linhas(tmp_path):
    n = stream.escrever_lotes([f'{{"i": {i}}}' for i in range(25)], tmp_path, 10)
    assert n == 3
    assert len(list(tmp_path.glob("lote-*.jsonl"))) == 3


def test_cli_grava_csv_ordenado_por_event_type(tmp_path):
    saida = tmp_path / "event_counts.csv"
    r = rodar("stream", AMOSTRA / "events.jsonl", saida)
    assert r.returncode == 0, r.stderr
    linhas = ler_csv(saida)
    assert linhas[0] == ["event_type", "count"]
    assert [l[0] for l in linhas[1:]] == sorted(esperado())
    assert {l[0]: int(l[1]) for l in linhas[1:]} == dict(esperado())
    b = bytes_saida(saida)
    assert b"\r" not in b and not b.startswith(b"\xef\xbb\xbf")


def test_aceita_diretorio_de_entrada(tmp_path):
    saida = tmp_path / "o.csv"
    assert rodar("stream", AMOSTRA, saida).returncode == 0


def test_codigo_usa_readstream_e_nao_le_como_lote():
    fonte = Path(stream.__file__).read_text(encoding="utf-8")
    assert "readStream" in fonte and "writeStream" in fonte
    assert "spark.read.json" not in fonte


def test_entrada_inexistente_codigo_3(tmp_path):
    assert rodar("stream", tmp_path / "nao.jsonl", tmp_path / "o.csv").returncode == 3