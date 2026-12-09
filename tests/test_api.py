"""Testes da API HTTP (servidor real numa thread, porta livre)."""

import http.client
import json
import socket
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

import pytest

from conftest import RUN_SH
from mercadofacil.estagios import api


@pytest.fixture(scope="module")
def dir_dados(tmp_path_factory, saidas_amostra):
    from mercadofacil.estagios import pipeline

    destino = tmp_path_factory.mktemp("api")
    for nome in ("revenue_by_category.csv", "top_categories.csv", "dashboard_dataset.csv"):
        (destino / nome).write_bytes((saidas_amostra / nome).read_bytes())
    resumo = pipeline.montar_resumo(saidas_amostra)
    (destino / "pipeline_summary.json").write_text(json.dumps(resumo, sort_keys=True), encoding="utf-8")
    # Categoria com acento, para testar UTF-8 e URL codificada.
    with open(destino / "revenue_by_category.csv", "a", encoding="utf-8") as arq:
        arq.write("eletrônicos usados,7.5\n")
    return destino


@pytest.fixture(scope="module")
def porta(dir_dados):
    servidor = api.criar_servidor(dir_dados, "127.0.0.1", 0)
    thread = threading.Thread(target=servidor.serve_forever, daemon=True)
    thread.start()
    yield servidor.server_address[1]
    servidor.shutdown()
    servidor.server_close()


def _req(porta, metodo, caminho):
    conexao = http.client.HTTPConnection("127.0.0.1", porta, timeout=10)
    conexao.request(metodo, caminho)
    resposta = conexao.getresponse()
    corpo = resposta.read()
    conexao.close()
    return resposta, corpo


def _get_json(porta, caminho):
    resposta, corpo = _req(porta, "GET", caminho)
    assert resposta.getheader("Content-Type") == "application/json; charset=utf-8"
    return resposta.status, json.loads(corpo.decode("utf-8")), corpo.decode("utf-8")


def test_health(porta):
    assert _get_json(porta, "/health")[:2] == (200, {"status": "ok"})


def test_receita_por_categoria_ordenada_com_2_casas(porta):
    status, dados, _ = _get_json(porta, "/receita-por-categoria")
    assert status == 200
    categorias = [d["category"] for d in dados]
    assert categorias == sorted(categorias)
    assert all(set(d) == {"category", "revenue"} for d in dados)
    assert all(isinstance(d["revenue"], str) and len(d["revenue"].split(".")[1]) == 2 for d in dados)
    assert {"category": "eletrônicos usados", "revenue": "7.50"} in dados


def test_receita_de_uma_categoria(porta):
    assert _get_json(porta, "/receita-por-categoria/livros")[:2] == (200, {"category": "livros", "revenue": "885.52"})
    status, dados, _ = _get_json(porta, "/receita-por-categoria/" + quote("eletrônicos usados"))
    assert (status, dados["revenue"]) == (200, "7.50")


def test_categoria_inexistente_404(porta):
    status, dados, _ = _get_json(porta, "/receita-por-categoria/naoexiste")
    assert status == 404 and set(dados) == {"erro"}


def test_top_categorias(porta, saidas_amostra):
    status, dados, _ = _get_json(porta, "/top-categorias")
    assert status == 200
    assert [d["rank"] for d in dados] == list(range(1, len(dados) + 1))
    primeiro = dados[0]
    assert set(primeiro) == {"category", "revenue", "rank", "pct_share"}
    assert isinstance(primeiro["rank"], int)
    assert isinstance(primeiro["revenue"], str) and isinstance(primeiro["pct_share"], str)


def test_resumo_e_chaves_ordenadas(porta, dir_dados):
    status, dados, texto = _get_json(porta, "/resumo")
    assert status == 200
    assert dados == json.loads((dir_dados / "pipeline_summary.json").read_text(encoding="utf-8"))
    assert texto == json.dumps(dados, ensure_ascii=False, sort_keys=True)


@pytest.mark.parametrize("caminho", ["/", "/nada", "/health/extra", "/resumo2"])
def test_caminho_inexistente_404(porta, caminho):
    status, dados, _ = _get_json(porta, caminho)
    assert status == 404 and "erro" in dados


@pytest.mark.parametrize("metodo", ["POST", "PUT", "DELETE", "PATCH"])
def test_metodo_nao_permitido_405(porta, metodo):
    resposta, corpo = _req(porta, metodo, "/receita-por-categoria")
    assert resposta.status == 405
    assert resposta.getheader("Allow") == "GET"
    assert "erro" in json.loads(corpo)


def test_requisicoes_concorrentes(porta):
    # Uma conexão "presa" sem enviar nada não pode bloquear as outras.
    presa = socket.create_connection(("127.0.0.1", porta))
    try:
        with ThreadPoolExecutor(max_workers=20) as pool:
            status = list(pool.map(lambda _: _get_json(porta, "/top-categorias")[0], range(100)))
        assert status == [200] * 100
    finally:
        presa.close()


def test_run_sh_api_fica_pronta_em_30s(dir_dados):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        livre = s.getsockname()[1]
    processo = subprocess.Popen([str(RUN_SH), "api", "--input", str(dir_dados), "--port", str(livre)], cwd="/")
    try:
        inicio = time.monotonic()
        while time.monotonic() - inicio < 30:
            try:
                if _get_json(livre, "/health")[0] == 200:
                    break
            except OSError:
                time.sleep(0.2)
        else:
            pytest.fail("api não respondeu /health em 30 s")
    finally:
        processo.terminate()
        assert processo.wait(timeout=10) == 0


def test_api_falha_sem_arquivos(tmp_path):
    r = subprocess.run([str(RUN_SH), "api", "--input", str(tmp_path), "--port", "0"], capture_output=True, timeout=30)
    assert r.returncode != 0
