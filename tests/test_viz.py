"""Testes do estágio viz."""
from decimal import Decimal

from mercadofacil.stages import viz
from util_estagios import ler_csv, rodar


def entrada(tmp_path, linhas):
    p = tmp_path / "top_categories.csv"
    p.write_text("\n".join(["category,revenue,rank"] + linhas) + "\n", encoding="utf-8")
    return p


def test_pct_share_formula_literal_e_soma_proxima_de_100(tmp_path):
    ent = entrada(tmp_path, ["a,50.00,1", "b,30.00,2", "c,20.00,3"])
    saida = tmp_path / "d.csv"
    assert rodar("viz", ent, saida).returncode == 0
    linhas = ler_csv(saida)
    assert linhas[0] == ["category", "revenue", "rank", "pct_share"]
    assert linhas[1:] == [["a", "50.00", "1", "50.00"], ["b", "30.00", "2", "30.00"], ["c", "20.00", "3", "20.00"]]


def test_soma_dos_pct_share_dentro_da_tolerancia(tmp_path):
    ent = entrada(tmp_path, ["a,100.00,1", "b,100.00,2", "c,100.00,3"])
    saida = tmp_path / "d.csv"
    assert rodar("viz", ent, saida).returncode == 0
    total = sum(Decimal(l[3]) for l in ler_csv(saida)[1:])
    assert abs(total - 100) <= Decimal("0.05") + Decimal("0.02")  # 33.33*3 = 99.99


def test_ordem_por_rank_mesmo_com_entrada_embaralhada(tmp_path):
    ent = entrada(tmp_path, ["b,1.00,2", "a,3.00,1"])
    saida = tmp_path / "d.csv"
    assert rodar("viz", ent, saida).returncode == 0
    assert [l[2] for l in ler_csv(saida)[1:]] == ["1", "2"]


def test_total_zero_da_0_00():
    r = viz.com_participacao([("a", 0.0, 1), ("b", 0.0, 2)])
    assert [x[3] for x in r] == ["0.00", "0.00"]


def test_cadeia_amostra_sql_dw_viz(tmp_path):
    from conftest import AMOSTRA
    rev, top, dash = tmp_path / "r.csv", tmp_path / "t.csv", tmp_path / "d.csv"
    assert rodar("sql", AMOSTRA, rev).returncode == 0
    assert rodar("dw", rev, top).returncode == 0
    assert rodar("viz", top, dash).returncode == 0
    linhas = ler_csv(dash)[1:]
    assert abs(sum(float(l[3]) for l in linhas) - 100) <= 0.05
    assert [int(l[2]) for l in linhas] == sorted(int(l[2]) for l in linhas)