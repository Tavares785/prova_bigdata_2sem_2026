"""Testes do estagio wordcount (tarefa 4.1): MapReduce em Python, sem Hadoop.

Escritos ANTES da implementacao. O calculo independente usa so
``collections.Counter`` sobre ``texto.split()`` e nao reutiliza nenhuma funcao do estagio.
"""
import ast
import os
import subprocess
import sys
import zlib
from collections import Counter
from pathlib import Path

import pytest
from hypothesis import given, settings, strategies as st

from conftest import AMOSTRA, RAIZ
from mercadofacil.io_utils import EntradaInexistente
from mercadofacil.stages import wordcount as wc

TITULOS = AMOSTRA / "titles.txt"
FASES = ("input_splits", "map_task", "combiner", "partitioner", "shuffle_sort", "reduce_task")


def esperado_independente(texto: str):
    """Resultado esperado: Counter + ordenacao (count desc, word asc por ponto de codigo)."""
    contagem = Counter(texto.split())
    return sorted(contagem.items(), key=lambda par: (-par[1], par[0]))


def lido(caminho: Path) -> str:
    return caminho.read_bytes().decode("utf-8")


# --- fase 1: split -----------------------------------------------------------

def test_input_splits_divide_em_blocos_de_linhas():
    assert wc.input_splits(["a", "b", "c", "d", "e"], 2) == [["a", "b"], ["c", "d"], ["e"]]


def test_input_splits_um_bloco_quando_cabe_tudo():
    assert wc.input_splits(["a", "b"], 10) == [["a", "b"]]


def test_input_splits_sem_linhas():
    assert wc.input_splits([], 3) == []


@pytest.mark.parametrize("tamanho", [0, -1])
def test_input_splits_rejeita_tamanho_invalido(tamanho):
    with pytest.raises(ValueError):
        wc.input_splits(["a"], tamanho)


# --- fase 2: map -------------------------------------------------------------

def test_map_task_emite_par_palavra_um_por_ocorrencia_sem_alterar_caixa():
    assert wc.map_task(["a B  a", "", "\tB\tc "]) == [("a", 1), ("B", 1), ("a", 1), ("B", 1), ("c", 1)]


def test_map_task_so_emite_unitarios():
    assert all(v == 1 for _, v in wc.map_task(["x y x z"]))


def test_map_task_usa_str_split_separador_de_espaco_em_branco():
    # \x0c (form feed) e \u00a0 (espaco sem quebra) sao espaco em branco para str.split()
    assert [k for k, _ in wc.map_task(["a\x0cb\u00a0c"])] == "a\x0cb\u00a0c".split()


# --- fase 3: combine ---------------------------------------------------------

def test_combiner_soma_localmente_e_deixa_chaves_unicas():
    saida = wc.combiner([("a", 1), ("b", 1), ("a", 1)])
    assert dict(saida) == {"a": 2, "b": 1}
    assert len({k for k, _ in saida}) == len(saida)


def test_combiner_preserva_a_soma_total():
    pares = wc.map_task(["a b a c a b"])
    assert sum(v for _, v in wc.combiner(pares)) == sum(v for _, v in pares)


# --- fase 4: partition -------------------------------------------------------

@pytest.mark.parametrize("palavra", ["mega", "tenis", "açaí", "Premium", "x"])
@pytest.mark.parametrize("reducers", [1, 2, 3, 7])
def test_partitioner_e_crc32_modulo_r(palavra, reducers):
    assert wc.partitioner(palavra, reducers) == zlib.crc32(palavra.encode("utf-8")) % reducers


def test_partitioner_nao_depende_de_pythonhashseed():
    codigo = (
        "from mercadofacil.stages import wordcount as wc;"
        "print([wc.partitioner(p, 5) for p in ('mega','tenis','acme','premium','umbrella')])"
    )
    saidas = set()
    for semente in ("0", "1", "12345"):
        r = subprocess.run(
            [sys.executable, "-c", codigo], capture_output=True, text=True,
            env={**os.environ, "PYTHONHASHSEED": semente, "PYTHONPATH": str(RAIZ / "src")},
        )
        assert r.returncode == 0, r.stderr
        saidas.add(r.stdout)
    assert len(saidas) == 1


def test_distribuir_envia_cada_palavra_a_um_unico_reducer():
    saidas_dos_maps = [wc.combiner(wc.map_task(["a b c a"])), wc.combiner(wc.map_task(["b c d d"]))]
    particoes = wc.distribuir_para_reducers(saidas_dos_maps, 3)
    assert len(particoes) == 3
    dono = {}
    for numero, particao in enumerate(particoes):
        for palavra, _ in particao:
            assert dono.setdefault(palavra, numero) == numero, "palavra em mais de um reducer"
            assert wc.partitioner(palavra, 3) == numero
    assert set(dono) == {"a", "b", "c", "d"}


def test_distribuir_nao_perde_nem_cria_contagem():
    saidas_dos_maps = [wc.combiner(wc.map_task(["a b c a"])), wc.combiner(wc.map_task(["b c d d"]))]
    total_antes = sum(v for s in saidas_dos_maps for _, v in s)
    total_depois = sum(v for p in wc.distribuir_para_reducers(saidas_dos_maps, 4) for _, v in p)
    assert total_antes == total_depois == 8


# --- fase 5: shuffle/sort ----------------------------------------------------

def test_shuffle_sort_agrupa_por_chave_e_ordena_as_chaves():
    assert wc.shuffle_sort([("b", 1), ("a", 2), ("b", 3)]) == [("a", [2]), ("b", [1, 3])]


def test_shuffle_sort_ordena_por_ponto_de_codigo():
    chaves = [k for k, _ in wc.shuffle_sort([("b", 1), ("B", 1), ("é", 1), ("z", 1), ("a", 1)])]
    assert chaves == sorted(chaves) == ["B", "a", "b", "z", "é"]


def test_shuffle_sort_vazio():
    assert wc.shuffle_sort([]) == []


# --- fase 6: reduce ----------------------------------------------------------

def test_reduce_task_soma_os_valores_de_cada_chave():
    assert wc.reduce_task([("a", [1, 2]), ("b", [3])]) == [("a", 3), ("b", 3)]


# --- merge final (ordenacao do contrato) --------------------------------------

def test_merge_aplica_count_decrescente_e_word_crescente():
    saida = wc.merge_saida([[("b", 2), ("a", 2)], [("c", 5), ("A", 2)]])
    assert saida == [("c", 5), ("A", 2), ("a", 2), ("b", 2)]


# --- encadeamento -------------------------------------------------------------

def test_as_seis_fases_rodam_nesta_ordem(monkeypatch):
    chamadas = []

    def espiar(nome):
        original = getattr(wc, nome)

        def embrulho(*args, **kwargs):
            chamadas.append(nome)
            return original(*args, **kwargs)
        monkeypatch.setattr(wc, nome, embrulho)

    for nome in ("input_splits", "map_task", "combiner", "distribuir_para_reducers", "shuffle_sort", "reduce_task", "merge_saida"):
        espiar(nome)
    wc.executar_mapreduce(["a b", "b c", "c d", "d e"], linhas_por_split=2, num_reducers=2, processos=1)
    primeiras = []
    for nome in chamadas:
        if nome not in primeiras:
            primeiras.append(nome)
    assert primeiras == [
        "input_splits", "map_task", "combiner", "distribuir_para_reducers", "shuffle_sort", "reduce_task", "merge_saida",
    ]


def test_codigo_nao_usa_hadoop_nem_spark_e_declara_isso():
    fonte = Path(wc.__file__).read_text(encoding="utf-8")
    arvore = ast.parse(fonte)
    importados = set()
    for no in ast.walk(arvore):
        if isinstance(no, ast.Import):
            importados |= {a.name.split(".")[0] for a in no.names}
        elif isinstance(no, ast.ImportFrom) and no.module:
            importados.add(no.module.split(".")[0])
    assert not ({"pyspark", "hadoop", "pydoop", "mrjob"} & importados), importados
    assert "não utiliza Hadoop" in (ast.get_docstring(arvore) or "")


def test_cada_fase_e_funcao_de_modulo_com_docstring():
    arvore = ast.parse(Path(wc.__file__).read_text(encoding="utf-8"))
    funcoes = {n.name: n for n in arvore.body if isinstance(n, ast.FunctionDef)}
    for nome in FASES + ("distribuir_para_reducers", "merge_saida", "executar_mapreduce", "executar"):
        assert nome in funcoes, nome
        assert ast.get_docstring(funcoes[nome]), f"{nome} sem docstring"


# --- resultado contra o calculo independente ----------------------------------

def test_amostra_real_igual_ao_counter_independente():
    esperado = esperado_independente(lido(TITULOS))
    obtido = wc.executar_mapreduce(TITULOS.read_bytes().decode("utf-8").splitlines(), processos=1)
    assert obtido == esperado
    assert sum(c for _, c in obtido) == len(lido(TITULOS).split())


def test_pool_de_processos_igual_ao_serial():
    linhas = [f"item{i % 7} grupo{i % 3} comum" for i in range(60)]
    serial = wc.executar_mapreduce(linhas, linhas_por_split=5, num_reducers=3, processos=1)
    paralelo = wc.executar_mapreduce(linhas, linhas_por_split=5, num_reducers=3, processos=2)
    assert serial == paralelo == esperado_independente("\n".join(linhas))


@settings(max_examples=60, deadline=None)
@given(
    linhas=st.lists(st.text(alphabet=st.characters(blacklist_categories=("Cs",)), max_size=30), max_size=15),
    por_split=st.integers(1, 5),
    reducers=st.integers(1, 4),
)
def test_propriedade_resultado_independe_de_splits_e_reducers(linhas, por_split, reducers):
    esperado = esperado_independente("\n".join(linhas))
    assert wc.executar_mapreduce(linhas, linhas_por_split=por_split, num_reducers=reducers, processos=1) == esperado


# --- executar(): arquivo de saida ---------------------------------------------

def test_executar_grava_csv_do_contrato(tmp_path):
    saida = tmp_path / "x" / "wordcount.csv"
    wc.executar(TITULOS, saida, {})
    dados = saida.read_bytes()
    assert dados.startswith(b"word,count\n")
    assert b"\r" not in dados and not dados.startswith(b"\xef\xbb\xbf")
    linhas = dados.decode("utf-8").split("\n")
    assert linhas[-1] == "", "deve terminar com \\n"
    pares = [tuple(l.split(",")) for l in linhas[1:-1]]
    assert [(p, int(c)) for p, c in pares] == esperado_independente(lido(TITULOS))
    assert all(c.isdigit() and "." not in c for _, c in pares), "count deve ser inteiro"


@pytest.mark.parametrize("terminador", ["\n", "\r\n", "\r"])
def test_executar_aceita_lf_crlf_e_cr(tmp_path, terminador):
    entrada = tmp_path / "t.txt"
    entrada.write_bytes(terminador.join(["mega tenis", "tenis acme", "mega"]).encode("utf-8"))
    saida = tmp_path / "o.csv"
    wc.executar(entrada, saida, {})
    assert saida.read_text(encoding="utf-8") == "word,count\nmega,2\ntenis,2\nacme,1\n"


def test_executar_preserva_caixa_e_ordena_por_ponto_de_codigo(tmp_path):
    entrada = tmp_path / "t.txt"
    entrada.write_text("Z a A z é a\n", encoding="utf-8")
    saida = tmp_path / "o.csv"
    wc.executar(entrada, saida, {})
    assert saida.read_text(encoding="utf-8").splitlines() == ["word,count", "a,2", "A,1", "Z,1", "z,1", "é,1"]


def test_executar_arquivo_vazio_gera_so_o_cabecalho(tmp_path):
    entrada = tmp_path / "t.txt"
    entrada.write_bytes(b"")
    saida = tmp_path / "o.csv"
    wc.executar(entrada, saida, {})
    assert saida.read_bytes() == b"word,count\n"


def test_executar_so_espacos_e_linhas_vazias(tmp_path):
    entrada = tmp_path / "t.txt"
    entrada.write_text("\n   \n\t\n", encoding="utf-8")
    saida = tmp_path / "o.csv"
    wc.executar(entrada, saida, {})
    assert saida.read_bytes() == b"word,count\n"


def test_executar_aceita_diretorio_com_titles_txt(tmp_path):
    (tmp_path / "titles.txt").write_text("a b a\n", encoding="utf-8")
    saida = tmp_path / "o.csv"
    wc.executar(tmp_path, saida, {})
    assert saida.read_text(encoding="utf-8") == "word,count\na,2\nb,1\n"


def test_executar_diretorio_sem_titles_txt_falha_como_entrada_inexistente(tmp_path):
    with pytest.raises(EntradaInexistente):
        wc.executar(tmp_path, tmp_path / "o.csv", {})
    assert not (tmp_path / "o.csv").exists()


def test_executar_e_deterministico_entre_execucoes(tmp_path):
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    wc.executar(TITULOS, a, {})
    wc.executar(TITULOS, b, {})
    assert a.read_bytes() == b.read_bytes()


def test_executar_utf8_invalido_falha_sem_gravar_saida(tmp_path):
    entrada = tmp_path / "t.txt"
    entrada.write_bytes(b"ok \xff\xfe ruim\n")
    saida = tmp_path / "o.csv"
    with pytest.raises(UnicodeDecodeError):
        wc.executar(entrada, saida, {})
    assert not saida.exists()

def test_split_padrao_gera_varios_splits_na_amostra(monkeypatch):
    """Com a amostra (10 linhas) o padrao deve dividir em varios splits (3 linhas cada), nao em um so."""
    linhas = lido(AMOSTRA / "titles.txt").splitlines()
    assert len(linhas) == 10
    vistos = []
    original = wc.input_splits

    def espiao(ls, n):
        resultado = original(ls, n)
        vistos.append([len(s) for s in resultado])
        return resultado

    monkeypatch.setattr(wc, "input_splits", espiao)
    wc.executar_mapreduce(linhas, processos=1)
    assert vistos == [[3, 3, 3, 1]]
