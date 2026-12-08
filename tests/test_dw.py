"""Testes do estágio dw."""
from decimal import Decimal

from mercadofacil.stages import dw
from util_estagios import ler_csv, rodar


def entrada(tmp_path, linhas, eol="\n"):
    p = tmp_path / "revenue_by_category.csv"
    p.write_text(eol.join(["category,revenue"] + linhas) + eol, encoding="utf-8", newline="")
    return p


def test_top5_de_7_categorias_com_desempate_por_nome(tmp_path):
    ent = entrada(tmp_path, ["g,10.00", "f,70.00", "e,50.00", "d,50.00", "c,90.00", "b,5.50", "a,1.00"])
    saida = tmp_path / "top.csv"
    assert rodar("dw", ent, saida).returncode == 0
    assert ler_csv(saida) == [
        ["category", "revenue", "rank"],
        ["c", "90.00", "1"], ["f", "70.00", "2"], ["d", "50.00", "3"], ["e", "50.00", "4"], ["g", "10.00", "5"],
    ]


def test_menos_de_5_categorias_e_rank_desde_1(tmp_path):
    ent = entrada(tmp_path, ["b,2.50", "a,10.00"], eol="\r\n")
    saida = tmp_path / "top.csv"
    assert rodar("dw", ent, saida).returncode == 0
    assert ler_csv(saida)[1:] == [["a", "10.00", "1"], ["b", "2.50", "2"]]


def test_somente_cabecalho(tmp_path):
    ent = entrada(tmp_path, [])
    saida = tmp_path / "top.csv"
    assert rodar("dw", ent, saida).returncode == 0
    assert ler_csv(saida) == [["category", "revenue", "rank"]]


def test_ranquear_unitario_empate_total():
    r = dw.ranquear([("b", Decimal("1.00")), ("a", Decimal("1.00"))])
    assert [(c, k) for c, _, k in r] == [("a", 1), ("b", 2)]


def test_amostra_encadeada_do_sql(tmp_path):
    from conftest import AMOSTRA
    rev = tmp_path / "revenue_by_category.csv"
    assert rodar("sql", AMOSTRA, rev).returncode == 0
    top = tmp_path / "top.csv"
    assert rodar("dw", rev, top).returncode == 0
    linhas = ler_csv(top)
    assert linhas[0] == ["category", "revenue", "rank"] and len(linhas) - 1 == 3
    valores = [Decimal(l[1]) for l in linhas[1:]]
    assert valores == sorted(valores, reverse=True) and [l[2] for l in linhas[1:]] == ["1", "2", "3"]