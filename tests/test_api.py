import json
import threading
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from pipeline_app.api_server import create_server


def create_outputs(directory):
    (directory / "revenue_by_category.csv").write_text(
        "category,revenue\ncasa,2.50\nlivros,10.00\n",
        encoding="utf-8",
    )
    (directory / "top_categories.csv").write_text(
        "category,revenue,rank\nlivros,10.00,1\ncasa,2.50,2\n",
        encoding="utf-8",
    )
    (directory / "dashboard_dataset.csv").write_text(
        "category,revenue,rank,pct_share\nlivros,10.00,1,80.00\ncasa,2.50,2,20.00\n",
        encoding="utf-8",
    )
    (directory / "pipeline_summary.json").write_text(
        json.dumps({"top_category": "livros"}), encoding="utf-8"
    )


def test_api_serves_queries_concurrently_and_returns_contract_errors(tmp_path):
    create_outputs(tmp_path)
    server = create_server(tmp_path, host="127.0.0.1", port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_address[1]}"

    try:
        with ThreadPoolExecutor(max_workers=4) as executor:
            responses = list(
                executor.map(
                    lambda _: urlopen(f"{base_url}/health").read().decode("utf-8"),
                    range(8),
                )
            )
        assert all(json.loads(response) == {"status": "ok"} for response in responses)

        with urlopen(f"{base_url}/receita-por-categoria/casa") as response:
            assert json.loads(response.read()) == {
                "category": "casa",
                "revenue": "2.50",
            }

        with urlopen(f"{base_url}/top-categorias") as response:
            assert json.loads(response.read())[0]["rank"] == 1

        try:
            urlopen(f"{base_url}/nao-existe")
        except HTTPError as error:
            assert error.code == 404
            assert "erro" in json.loads(error.read())
        else:
            raise AssertionError("Caminho inexistente deveria responder 404.")

        request = Request(f"{base_url}/health", method="POST")
        try:
            urlopen(request)
        except HTTPError as error:
            assert error.code == 405
            assert "erro" in json.loads(error.read())
        else:
            raise AssertionError("Método não permitido deveria responder 405.")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
