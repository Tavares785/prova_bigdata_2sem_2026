"""Estágio api — serviço HTTP de consulta, somente leitura.

Implementado com ``http.server.ThreadingHTTPServer`` (biblioteca padrão): cada
conexão é atendida numa thread própria, então clientes concorrentes não esperam
uns pelos outros. Os arquivos são lidos uma única vez na inicialização e mantidos
em memória como estruturas imutáveis, o que torna as leituras concorrentes
seguras sem locks.
"""
from __future__ import annotations

import json
import signal
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import MappingProxyType
from urllib.parse import unquote, urlsplit

from mercadofacil.io_utils import money, read_csv

REQUIRED_FILES = (
    "revenue_by_category.csv",
    "top_categories.csv",
    "dashboard_dataset.csv",
    "pipeline_summary.json",
)


class DataStore:
    """Dados carregados na inicialização (somente leitura)."""

    def __init__(self, input_dir: Path):
        missing = [f for f in REQUIRED_FILES if not (input_dir / f).exists()]
        if missing:
            raise FileNotFoundError(f"arquivos ausentes em {input_dir}: {', '.join(missing)}")

        revenue = [
            {"category": r["category"], "revenue": money(float(r["revenue"]))}
            for r in read_csv(input_dir / "revenue_by_category.csv")
        ]
        self.revenue_by_category = tuple(sorted(revenue, key=lambda r: r["category"]))
        self.revenue_index = MappingProxyType({r["category"]: r for r in self.revenue_by_category})

        dashboard = [
            {
                "category": r["category"],
                "revenue": money(float(r["revenue"])),
                "rank": int(r["rank"]),
                "pct_share": money(float(r["pct_share"])),
            }
            for r in read_csv(input_dir / "dashboard_dataset.csv")
        ]
        self.top_categories = tuple(sorted(dashboard, key=lambda r: r["rank"]))

        with (input_dir / "pipeline_summary.json").open(encoding="utf-8") as fh:
            self.summary = json.load(fh)


ROUTES = ("/health", "/receita-por-categoria", "/top-categorias", "/resumo")
CATEGORY_PREFIX = "/receita-por-categoria/"


def make_handler(store: DataStore):
    class Handler(BaseHTTPRequestHandler):
        server_version = "MercadoFacilAPI/1.0"
        protocol_version = "HTTP/1.1"

        # -- utilitários --------------------------------------------------
        def _send(self, status: int, payload, extra_headers: dict | None = None) -> None:
            body = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            for k, v in (extra_headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _path(self) -> str:
            path = unquote(urlsplit(self.path).path)
            return path.rstrip("/") or "/"

        def _is_known(self, path: str) -> bool:
            return path in ROUTES or (path.startswith(CATEGORY_PREFIX) and len(path) > len(CATEGORY_PREFIX))

        # -- GET ----------------------------------------------------------
        def do_GET(self) -> None:  # noqa: N802 (nome exigido pelo http.server)
            path = self._path()
            if path == "/health":
                return self._send(200, {"status": "ok"})
            if path == "/receita-por-categoria":
                return self._send(200, list(store.revenue_by_category))
            if path.startswith(CATEGORY_PREFIX):
                category = path[len(CATEGORY_PREFIX):]
                item = store.revenue_index.get(category)
                if item is None:
                    return self._send(404, {"erro": f"categoria '{category}' não encontrada"})
                return self._send(200, item)
            if path == "/top-categorias":
                return self._send(200, list(store.top_categories))
            if path == "/resumo":
                return self._send(200, store.summary)
            return self._send(404, {"erro": f"caminho '{path}' não encontrado"})

        # -- demais métodos -------------------------------------------------
        def _not_allowed(self) -> None:
            path = self._path()
            if not self._is_known(path):
                return self._send(404, {"erro": f"caminho '{path}' não encontrado"})
            return self._send(405, {"erro": f"método {self.command} não permitido; use GET"},
                              {"Allow": "GET"})

        do_POST = do_PUT = do_PATCH = do_DELETE = do_HEAD = do_OPTIONS = _not_allowed

        def log_message(self, fmt: str, *args) -> None:
            sys.stderr.write(f"[api] {self.address_string()} {fmt % args}\n")

    return Handler


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def build_server(input_dir: Path, host: str = "0.0.0.0", port: int = 8000) -> Server:
    store = DataStore(input_dir)
    return Server((host, port), make_handler(store))


def serve(input_dir: Path, port: int = 8000) -> None:
    if not input_dir.is_dir():
        raise NotADirectoryError(f"a API espera um diretório: {input_dir}")
    server = build_server(input_dir, "0.0.0.0", port)

    def _stop(signum, frame):  # encerra limpo com SIGTERM (docker stop)
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, _stop)
    print(f"[api] ouvindo em http://0.0.0.0:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
