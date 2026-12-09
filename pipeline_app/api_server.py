"""API HTTP local de consulta aos resultados do pipeline."""

from __future__ import annotations

import csv
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit


def _load_outputs(input_path: str | Path) -> dict:
    directory = Path(input_path)
    if not directory.is_dir():
        raise FileNotFoundError(f"Diretório de entrada não encontrado: {directory}")
    names = (
        "revenue_by_category.csv",
        "top_categories.csv",
        "dashboard_dataset.csv",
        "pipeline_summary.json",
    )
    missing = [name for name in names if not (directory / name).is_file()]
    if missing:
        raise FileNotFoundError(
            f"Arquivos obrigatórios ausentes em {directory}: {', '.join(missing)}"
        )

    def read_csv(name: str) -> list[dict[str, str]]:
        with (directory / name).open(encoding="utf-8", newline="") as source:
            return list(csv.DictReader(source))

    with (directory / "pipeline_summary.json").open(encoding="utf-8") as source:
        summary = json.load(source)
    return {
        "revenue": read_csv("revenue_by_category.csv"),
        "top": read_csv("top_categories.csv"),
        "dashboard": read_csv("dashboard_dataset.csv"),
        "summary": summary,
    }


def create_server(input_path: str | Path, host: str = "0.0.0.0", port: int = 8000):
    """Cria servidor concorrente e mantém os dados de consulta em memória."""
    data = _load_outputs(input_path)

    class RequestHandler(BaseHTTPRequestHandler):
        def _send_json(self, status: int, value: object) -> None:
            payload = json.dumps(
                value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            ).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(payload)

        def send_error(self, code, message=None, explain=None):
            status = 405 if code == 501 else code
            text = "Método não permitido." if status == 405 else "Requisição inválida."
            self._send_json(status, {"erro": text})

        def do_GET(self) -> None:
            path = unquote(urlsplit(self.path).path)
            if path == "/health":
                self._send_json(200, {"status": "ok"})
            elif path == "/receita-por-categoria":
                rows = [
                    {
                        "category": row["category"],
                        "revenue": f"{float(row['revenue']):.2f}",
                    }
                    for row in data["revenue"]
                ]
                rows.sort(key=lambda row: row["category"])
                self._send_json(200, rows)
            elif path.startswith("/receita-por-categoria/"):
                category = path.removeprefix("/receita-por-categoria/")
                match = next(
                    (row for row in data["revenue"] if row["category"] == category),
                    None,
                )
                if match is None:
                    self._send_json(
                        404, {"erro": f"Categoria não encontrada: {category}"}
                    )
                else:
                    self._send_json(
                        200,
                        {
                            "category": match["category"],
                            "revenue": f"{float(match['revenue']):.2f}",
                        },
                    )
            elif path == "/top-categorias":
                rows = [
                    {
                        "category": row["category"],
                        "revenue": f"{float(row['revenue']):.2f}",
                        "rank": int(row["rank"]),
                        "pct_share": f"{float(row['pct_share']):.2f}",
                    }
                    for row in data["dashboard"]
                ]
                rows.sort(key=lambda row: row["rank"])
                self._send_json(200, rows)
            elif path == "/resumo":
                self._send_json(200, data["summary"])
            else:
                self._send_json(404, {"erro": f"Caminho não encontrado: {path}"})

        def do_HEAD(self) -> None:
            self.do_GET()

    return ThreadingHTTPServer((host, port), RequestHandler)


def serve(input_path: str | Path, port: int = 8000) -> None:
    """Serve em primeiro plano até o encerramento pelo operador."""
    server = create_server(input_path, port=port)
    try:
        print(f"API pronta em http://0.0.0.0:{port}", flush=True)
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
