"""Testes dos utilitarios de entrada e saida (Fase 3)."""
import json
from decimal import Decimal
from pathlib import Path

import pytest

from mercadofacil.io_utils import (
    EntradaInexistente,
    ErroUso,
    dois_decimais,
    escrever_csv,
    escrever_json,
    ler_linhas,
    resolver_entrada,
)


# --- dois_decimais -----------------------------------------------------------

@pytest.mark.parametrize(
    "valor, esperado",
    [
        (Decimal("0"), "0.00"),
        (Decimal("1"), "1.00"),
        (Decimal("2.5"), "2.50"),
        (Decimal("1234.5"), "1234.50"),
        (Decimal("1E+3"), "1000.00"),
        (0, "0.00"),
        (7, "7.00"),
        ("10.1", "10.10"),
        (0.1 + 0.2, "0.30"),
        (1e6, "1000000.00"),
        (100.0, "100.00"),
        (Decimal("2.665"), "2.66"),   # meio para par (contexto padrao do Decimal)
        (Decimal("2.675"), "2.68"),
    ],
)
def test_dois_decimais(valor, esperado):
    assert dois_decimais(valor) == esperado


def test_dois_decimais_float_segue_a_formula_literal_do_readme():
    # 2.675 em binario e 2.67499999...; a formula do README (f"{x:.2f}") da 2.67
    assert dois_decimais(2.675) == f"{2.675:.2f}" == "2.67"


def test_soma_decimal_de_precos_com_2_casas_e_exata():
    soma = sum(Decimal(p) for p in ("277.29", "126.41", "0.10", "0.20"))
    # 277.29 + 126.41 + 0.10 + 0.20 = 404.00 (em float, 0.1 + 0.2 daria 0.30000000000000004)
    assert soma == Decimal("404.00")
    assert dois_decimais(soma) == "404.00"


@pytest.mark.parametrize("invalido", [float("nan"), float("inf"), float("-inf"), Decimal("NaN"), Decimal("Infinity")])
def test_dois_decimais_rejeita_nao_finitos(invalido):
    with pytest.raises(ValueError):
        dois_decimais(invalido)


def test_dois_decimais_rejeita_texto_nao_numerico():
    with pytest.raises(ValueError):
        dois_decimais("abc")


def test_dois_decimais_rejeita_tipos_invalidos():
    with pytest.raises(TypeError):
        dois_decimais(True)
    with pytest.raises(TypeError):
        dois_decimais(None)


# --- resolver_entrada --------------------------------------------------------

def test_resolver_entrada_arquivo(tmp_path):
    f = tmp_path / "titles.txt"
    f.write_text("a", encoding="utf-8")
    assert resolver_entrada(f) == f.resolve()
    assert resolver_entrada(f, "titles.txt") == f.resolve()


def test_resolver_entrada_diretorio_com_nome(tmp_path):
    f = tmp_path / "revenue_by_category.csv"
    f.write_text("category,revenue\n", encoding="utf-8")
    assert resolver_entrada(tmp_path, "revenue_by_category.csv") == f.resolve()


def test_resolver_entrada_diretorio_sem_nome(tmp_path):
    assert resolver_entrada(tmp_path) == tmp_path.resolve()


def test_resolver_entrada_diretorio_sem_o_arquivo(tmp_path):
    with pytest.raises(EntradaInexistente):
        resolver_entrada(tmp_path, "nao_existe.csv")


def test_resolver_entrada_inexistente(tmp_path):
    with pytest.raises(EntradaInexistente):
        resolver_entrada(tmp_path / "nada")


# --- ler_linhas --------------------------------------------------------------

@pytest.mark.parametrize("terminador", ["\n", "\r\n"])
def test_ler_linhas_aceita_lf_e_crlf(tmp_path, terminador):
    f = tmp_path / "t.txt"
    f.write_bytes(("mega tenis acme" + terminador + "premium livro acme" + terminador).encode("utf-8"))
    assert ler_linhas(f) == ["mega tenis acme", "premium livro acme"]


def test_ler_linhas_utf8(tmp_path):
    f = tmp_path / "t.txt"
    f.write_text("açaí ótimo\n", encoding="utf-8")
    assert ler_linhas(f) == ["açaí ótimo"]


# --- escrever_csv ------------------------------------------------------------

def test_escrever_csv_formato_do_readme(tmp_path):
    destino = tmp_path / "saida" / "r.csv"  # o diretorio pai nao existe: deve ser criado
    escrever_csv(destino, ["category", "revenue"], [("moda", "10.50"), ("livros", "3.00")])
    dados = destino.read_bytes()
    assert dados == b"category,revenue\nmoda,10.50\nlivros,3.00\n"
    assert not dados.startswith(b"\xef\xbb\xbf"), "sem BOM"
    assert b"\r" not in dados, "quebra de linha deve ser \\n"


def test_escrever_csv_utf8_e_aspas(tmp_path):
    destino = tmp_path / "c.csv"
    escrever_csv(destino, ["word", "count"], [("açaí", 2), ("a,b", 1)])
    assert destino.read_text(encoding="utf-8") == 'word,count\naçaí,2\n"a,b",1\n'


def test_escrever_csv_sem_coluna_de_indice(tmp_path):
    destino = tmp_path / "c.csv"
    escrever_csv(destino, ["a", "b"], [(1, 2)])
    assert destino.read_text(encoding="utf-8").splitlines()[0] == "a,b"


def test_escrever_csv_atomico_nao_deixa_temporarios_e_substitui(tmp_path):
    destino = tmp_path / "c.csv"
    destino.write_text("antigo\n", encoding="utf-8")
    escrever_csv(destino, ["a"], [(1,)])
    assert destino.read_text(encoding="utf-8") == "a\n1\n"
    assert [p.name for p in tmp_path.iterdir()] == ["c.csv"]


def test_escrever_csv_recusa_diretorio(tmp_path):
    with pytest.raises(ErroUso):
        escrever_csv(tmp_path, ["a"], [])


def test_escrever_csv_falha_nao_deixa_temporario(tmp_path):
    class Quebra:
        def __iter__(self):
            raise RuntimeError("falha no meio")
    with pytest.raises(RuntimeError):
        escrever_csv(tmp_path / "c.csv", ["a"], Quebra())
    assert list(tmp_path.iterdir()) == []


# --- escrever_json -----------------------------------------------------------

def test_escrever_json_chaves_ordenadas_e_utf8(tmp_path):
    destino = tmp_path / "j" / "c.json"
    escrever_json(destino, {"moda": 3, "eletronicos": 4, "livros": {"z": 1, "a": 2}, "açaí": 1})
    texto = destino.read_text(encoding="utf-8")
    assert texto.endswith("\n")
    objeto = json.loads(texto)
    assert list(objeto) == sorted(objeto)
    assert list(objeto["livros"]) == ["a", "z"]
    assert "açaí" in texto, "ensure_ascii deve ser False"
    assert not destino.read_bytes().startswith(b"\xef\xbb\xbf")


def test_escrever_json_float_e_inteiro_preservados(tmp_path):
    destino = tmp_path / "m.json"
    escrever_json(destino, {"accuracy": 0.9444})
    assert json.loads(destino.read_text(encoding="utf-8")) == {"accuracy": 0.9444}
