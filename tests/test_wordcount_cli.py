"""Testes de ponta a ponta do estagio wordcount pelo run.sh (tarefa 4.1).

Executam o ``run.sh`` como um processo real e comparam a saida com um calculo
independente (``collections.Counter`` sobre ``texto.split()``).
"""
import subprocess
from collections import Counter
from pathlib import Path

from conftest import AMOSTRA, RUN_SH

TITULOS = AMOSTRA / "titles.txt"


def rodar(*args, cwd=None):
    return subprocess.run(
        ["bash", str(RUN_SH), "wordcount", *map(str, args)],
        cwd=cwd, capture_output=True, text=True, timeout=180,
    )


def esperado_csv(texto: str) -> str:
    contagem = Counter(texto.split())
    ordenado = sorted(contagem.items(), key=lambda par: (-par[1], par[0]))
    return "word,count\n" + "".join(f"{p},{c}\n" for p, c in ordenado)


def test_run_sh_amostra_codigo_zero_e_saida_igual_ao_counter(tmp_path):
    saida = tmp_path / "wordcount.csv"
    r = rodar("--input", TITULOS, "--output", saida)
    assert r.returncode == 0, r.stderr
    assert saida.read_bytes() == esperado_csv(TITULOS.read_bytes().decode("utf-8")).encode("utf-8")


def test_run_sh_saida_e_um_unico_arquivo_sem_temporarios(tmp_path):
    destino = tmp_path / "saida"
    r = rodar("--input", TITULOS, "--output", destino / "wordcount.csv")
    assert r.returncode == 0, r.stderr
    assert [p.name for p in destino.iterdir()] == ["wordcount.csv"]
    assert (destino / "wordcount.csv").is_file()


def test_run_sh_cabecalho_e_ordenacao_da_amostra(tmp_path):
    saida = tmp_path / "w.csv"
    assert rodar("--input", TITULOS, "--output", saida).returncode == 0
    linhas = saida.read_text(encoding="utf-8").splitlines()
    assert linhas[0] == "word,count"
    pares = [(l.split(",")[0], int(l.split(",")[1])) for l in linhas[1:]]
    assert pares == sorted(pares, key=lambda p: (-p[1], p[0]))
    contagens = [c for _, c in pares]
    assert contagens == sorted(contagens, reverse=True)


def test_run_sh_aceita_diretorio_de_entrada(tmp_path):
    saida = tmp_path / "w.csv"
    r = rodar("--input", AMOSTRA, "--output", saida)
    assert r.returncode == 0, r.stderr
    assert saida.read_text(encoding="utf-8") == esperado_csv(TITULOS.read_bytes().decode("utf-8"))


def test_run_sh_crlf_e_lf_dao_o_mesmo_resultado(tmp_path):
    base = "mega tenis acme\npremium livro acme\nsuper tenis umbrella\n"
    lf, crlf = tmp_path / "lf.txt", tmp_path / "crlf.txt"
    lf.write_bytes(base.encode("utf-8"))
    crlf.write_bytes(base.replace("\n", "\r\n").encode("utf-8"))
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    assert rodar("--input", lf, "--output", a).returncode == 0
    assert rodar("--input", crlf, "--output", b).returncode == 0
    assert a.read_bytes() == b.read_bytes() == esperado_csv(base).encode("utf-8")


def test_run_sh_entrada_inexistente_retorna_3_sem_saida(tmp_path):
    saida = tmp_path / "w.csv"
    r = rodar("--input", tmp_path / "nada.txt", "--output", saida)
    assert r.returncode == 3
    assert not saida.exists()


def test_run_sh_diretorio_sem_titles_retorna_3(tmp_path):
    vazio = tmp_path / "vazio"
    vazio.mkdir()
    saida = tmp_path / "w.csv"
    r = rodar("--input", vazio, "--output", saida)
    assert r.returncode == 3
    assert not saida.exists()


def test_run_sh_utf8_invalido_retorna_diferente_de_zero_sem_saida(tmp_path):
    entrada = tmp_path / "t.txt"
    entrada.write_bytes(b"ok \xff\xfe\n")
    saida = tmp_path / "w.csv"
    r = rodar("--input", entrada, "--output", saida)
    assert r.returncode == 1
    assert "wordcount" in r.stderr
    assert not saida.exists()


def test_run_sh_de_outro_diretorio_com_caminhos_relativos(tmp_path):
    (tmp_path / "dados").mkdir()
    (tmp_path / "dados" / "titles.txt").write_text("b a b\n", encoding="utf-8")
    r = rodar("--input", "dados/titles.txt", "--output", "saida/w.csv", cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "saida" / "w.csv").read_text(encoding="utf-8") == "word,count\nb,2\na,1\n"
