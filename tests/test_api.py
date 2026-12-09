import json
import subprocess
import sys
import time
import urllib.error
import urllib.request


def _get(url, metodo="GET"):
    req = urllib.request.Request(url, method=metodo)
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_endpoints(tmp_path):
    (tmp_path / "revenue_by_category.csv").write_text(
        "category,revenue\nlivros,10.00\nmoda,5.00\n", encoding="utf-8")
    (tmp_path / "top_categories.csv").write_text(
        "category,revenue,rank\nlivros,10.00,1\nmoda,5.00,2\n",
        encoding="utf-8")
    (tmp_path / "dashboard_dataset.csv").write_text(
        "category,revenue,rank,pct_share\nlivros,10.00,1,66.67\nmoda,5.00,2,33.33\n",
        encoding="utf-8")
    (tmp_path / "pipeline_summary.json").write_text(
        '{"top_category": "livros"}', encoding="utf-8")

    porta = 8791
    proc = subprocess.Popen([
        sys.executable, "src/api.py", "--input", str(tmp_path),
        "--port", str(porta)
    ])
    base = f"http://localhost:{porta}"
    try:
        for _ in range(30):
            try:
                status, corpo = _get(base + "/health")
                break
            except Exception:
                time.sleep(0.3)
        else:
            raise AssertionError("A API não respondeu dentro do prazo")

        assert status == 200 and corpo == {"status": "ok"}
        assert _get(base + "/receita-por-categoria/livros")[1]["revenue"] == "10.00"
        assert _get(base + "/top-categorias")[1][0]["rank"] == 1
        assert _get(base + "/receita-por-categoria/xyz")[0] == 404
        assert _get(base + "/nada")[0] == 404
        assert _get(base + "/health", "POST")[0] == 405
    finally:
        proc.terminate()
        proc.wait(timeout=5)
