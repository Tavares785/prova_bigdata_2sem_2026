"""Testes da API: sobe o servidor real (processo próprio, via run.sh) numa porta livre."""
import json
import os
import socket
import subprocess
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from conftest import RUN_SH


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _call(base, path, method="GET"):
    req = urllib.request.Request(base + path, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, resp.headers, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        body = err.read().decode("utf-8")
        return err.code, err.headers, json.loads(body) if body else None


@pytest.fixture(scope="module")
def api(outputs):
    port = _free_port()
    proc = subprocess.Popen(["bash", str(RUN_SH), "api", "--input", str(outputs), "--port", str(port)],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    base = f"http://127.0.0.1:{port}"
    deadline = time.time() + 30
    while time.time() < deadline:
        try:
            if _call(base, "/health")[0] == 200:
                break
        except (urllib.error.URLError, ConnectionError, OSError):
            time.sleep(0.2)
    else:
        proc.kill()
        pytest.fail("API não ficou pronta em 30 s")
    yield base
    proc.terminate()
    proc.wait(timeout=10)


def test_health(api):
    status, headers, body = _call(api, "/health")
    assert status == 200 and body == {"status": "ok"}
    assert headers["Content-Type"].startswith("application/json")


def test_receita_por_categoria(api, outputs):
    status, _, body = _call(api, "/receita-por-categoria")
    assert status == 200
    lines = (outputs / "revenue_by_category.csv").read_text(encoding="utf-8").splitlines()[1:]
    assert body == [{"category": l.split(",")[0], "revenue": l.split(",")[1]} for l in lines]
    assert [b["category"] for b in body] == sorted(b["category"] for b in body)


def test_receita_uma_categoria_e_404(api):
    _, _, todas = _call(api, "/receita-por-categoria")
    alvo = todas[0]
    assert _call(api, f"/receita-por-categoria/{alvo['category']}")[2] == alvo
    status, _, body = _call(api, "/receita-por-categoria/nao-existe")
    assert status == 404 and "erro" in body


def test_top_categorias(api, outputs):
    status, _, body = _call(api, "/top-categorias")
    assert status == 200
    assert [b["rank"] for b in body] == list(range(1, len(body) + 1))
    for b in body:
        assert set(b) == {"category", "revenue", "rank", "pct_share"}
        assert isinstance(b["rank"], int)
        assert isinstance(b["revenue"], str) and len(b["revenue"].split(".")[1]) == 2
        assert isinstance(b["pct_share"], str) and len(b["pct_share"].split(".")[1]) == 2


def test_resumo(api, outputs):
    status, _, body = _call(api, "/resumo")
    assert status == 200
    assert body == json.loads((outputs / "pipeline_summary.json").read_text(encoding="utf-8"))


def test_404_e_405(api):
    status, _, body = _call(api, "/nao-existe")
    assert status == 404 and "erro" in body
    status, _, body = _call(api, "/health", method="POST")
    assert status == 405 and "erro" in body
    status, _, body = _call(api, "/top-categorias", method="DELETE")
    assert status == 405 and "erro" in body


def test_chaves_ordenadas(api):
    raw = urllib.request.urlopen(api + "/resumo", timeout=5).read().decode("utf-8")
    assert raw == json.dumps(json.loads(raw), ensure_ascii=False, sort_keys=True)


def test_requisicoes_concorrentes(api):
    with ThreadPoolExecutor(max_workers=20) as pool:
        results = list(pool.map(lambda _: _call(api, "/top-categorias")[0], range(100)))
    assert results == [200] * 100
