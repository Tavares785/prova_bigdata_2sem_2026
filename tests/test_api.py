"""Testes do estágio api: processo real via run.sh, requisições HTTP reais."""
import http.client
import json
import socket
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

import pytest

from conftest import RUN_SH

RECEITA = "category,revenue\neletronicos,100.50\nmoda,20.00\nlivros,3.00\n"
TOP = "category,revenue,rank\neletronicos,100.50,1\nmoda,20.00,2\nlivros,3.00,3\n"
DASH = ("category,revenue,rank,pct_share\neletronicos,100.50,1,81.37\nmoda,20.00,2,16.19\n"
        "livros,3.00,3,2.43\n")
RESUMO = {"event_counts": {"view": 1}, "top_category": "eletronicos"}


def porta_livre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def api(tmp_path_factory):
    d = tmp_path_factory.mktemp("api")
    (d / "revenue_by_category.csv").write_text(RECEITA, encoding="utf-8")
    (d / "top_categories.csv").write_text(TOP, encoding="utf-8")
    (d / "dashboard_dataset.csv").write_text(DASH, encoding="utf-8")
    (d / "pipeline_summary.json").write_text(json.dumps(RESUMO), encoding="utf-8")
    antes = {p.name: p.read_bytes() for p in d.iterdir()}
    porta = porta_livre()
    t0 = time.time()
    proc = subprocess.Popen([str(RUN_SH), "api", "--input", str(d), "--port", str(porta)],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    pronto = None
    while time.time() - t0 < 30:
        try:
            c = http.client.HTTPConnection("127.0.0.1", porta, timeout=2)
            c.request("GET", "/health")
            if c.getresponse().status == 200:
                pronto = time.time() - t0
                break
        except OSError:
            time.sleep(0.2)
    assert pronto is not None, "/health nao respondeu em 30 s"
    yield porta, pronto
    proc.terminate()
    proc.wait(timeout=10)
    assert {p.name: p.read_bytes() for p in d.iterdir()} == antes  # somente leitura


def req(porta, metodo, caminho):
    c = http.client.HTTPConnection("127.0.0.1", porta, timeout=10)
    c.request(metodo, caminho)
    r = c.getresponse()
    corpo = r.read()
    return r.status, r.getheader("Content-Type"), corpo


def test_health_em_menos_de_30_s(api):
    porta, pronto = api
    assert pronto < 30
    s, ct, corpo = req(porta, "GET", "/health")
    assert s == 200 and "application/json" in ct and json.loads(corpo) == {"status": "ok"}


def test_receita_por_categoria_ordenada(api):
    s, _, corpo = req(api[0], "GET", "/receita-por-categoria")
    assert s == 200
    assert json.loads(corpo) == [
        {"category": "eletronicos", "revenue": "100.50"},
        {"category": "livros", "revenue": "3.00"},
        {"category": "moda", "revenue": "20.00"},
    ]


def test_receita_de_uma_categoria_e_404(api):
    s, _, corpo = req(api[0], "GET", "/receita-por-categoria/moda")
    assert s == 200 and json.loads(corpo) == {"category": "moda", "revenue": "20.00"}
    s, _, corpo = req(api[0], "GET", "/receita-por-categoria/" + quote("inexistente ç"))
    assert s == 404 and list(json.loads(corpo)) == ["erro"]


def test_top_categorias_com_rank_inteiro(api):
    s, _, corpo = req(api[0], "GET", "/top-categorias")
    dados = json.loads(corpo)
    assert s == 200 and [d["rank"] for d in dados] == [1, 2, 3]
    assert dados[0] == {"category": "eletronicos", "pct_share": "81.37", "rank": 1, "revenue": "100.50"}
    assert corpo.decode().index('"category"') < corpo.decode().index('"pct_share"')  # chaves ordenadas


def test_resumo(api):
    s, _, corpo = req(api[0], "GET", "/resumo")
    assert s == 200 and json.loads(corpo) == RESUMO


def test_caminho_inexistente_404_e_metodo_405(api):
    s, ct, corpo = req(api[0], "GET", "/nada")
    assert s == 404 and "erro" in json.loads(corpo)
    for m in ("POST", "PUT", "DELETE", "PATCH"):
        s, _, corpo = req(api[0], m, "/health")
        assert s == 405 and "erro" in json.loads(corpo), m


def test_20_clientes_concorrentes(api):
    porta = api[0]
    with ThreadPoolExecutor(max_workers=20) as ex:
        resultados = list(ex.map(lambda i: req(porta, "GET", "/receita-por-categoria" if i % 2 else "/top-categorias"),
                                 range(100)))
    assert all(s == 200 for s, _, _ in resultados)


def test_diretorio_sem_arquivos_codigo_3(tmp_path):
    r = subprocess.run([str(RUN_SH), "api", "--input", str(tmp_path), "--port", str(porta_livre())],
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 3