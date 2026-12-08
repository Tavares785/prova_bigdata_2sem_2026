"""Estágio ``api``: serviço HTTP somente leitura sobre as saídas dos estágios.

``http.server.ThreadingHTTPServer`` (biblioteca padrão), em processo próprio: uma thread por
requisição. Os dados são lidos uma vez na inicialização e não são alterados. Todas as
respostas são JSON UTF-8 com chaves ordenadas.
"""
from __future__ import annotations

import csv
import json
import sys
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import unquote, urlsplit

from ..io_utils import EntradaInexistente

ARQUIVOS = ("revenue_by_category.csv", "top_categories.csv", "dashboard_dataset.csv", "pipeline_summary.json")
PORTA_PADRAO = 8000


@dataclass(frozen=True)
class Dados:
    receita: Tuple[Dict[str, str], ...]
    dashboard: Tuple[Dict[str, Any], ...]
    resumo: Dict[str, Any]


def _csv(caminho: Path) -> List[Dict[str, str]]:
    return list(csv.DictReader(caminho.read_bytes().decode("utf-8").splitlines()))


def carregar(diretorio: Path) -> Dados:
    diretorio = Path(diretorio)
    faltando = [n for n in ARQUIVOS if not (diretorio / n).is_file()]
    if faltando:
        raise EntradaInexistente(f"arquivos ausentes em '{diretorio}': {faltando}")
    receita = sorted(
        ({"category": l["category"], "revenue": l["revenue"]} for l in _csv(diretorio / "revenue_by_category.csv")),
        key=lambda x: x["category"],
    )
    dashboard = sorted(
        ({"category": l["category"], "pct_share": l["pct_share"], "rank": int(l["rank"]), "revenue": l["revenue"]}
         for l in _csv(diretorio / "dashboard_dataset.csv")),
        key=lambda x: x["rank"],
    )
    resumo = json.loads((diretorio / "pipeline_summary.json").read_bytes().decode("utf-8"))
    return Dados(tuple(receita), tuple(dashboard), resumo)


def criar_handler(dados: Dados):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "MercadoFacilAPI/1.0"

        def log_message(self, formato, *args):  # silencia o log por requisição
            return

        def _responder(self, status: int, corpo: Any, extra: Optional[Dict[str, str]] = None):
            bytes_ = json.dumps(corpo, sort_keys=True, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(bytes_)))
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(bytes_)

        def _roteia(self) -> None:
            caminho = urlsplit(self.path).path
            if caminho == "/health":
                return self._responder(200, {"status": "ok"})
            if caminho == "/receita-por-categoria":
                return self._responder(200, list(dados.receita))
            if caminho.startswith("/receita-por-categoria/"):
                categoria = unquote(caminho[len("/receita-por-categoria/"):])
                for item in dados.receita:
                    if item["category"] == categoria:
                        return self._responder(200, item)
                return self._responder(404, {"erro": f"categoria nao encontrada: {categoria}"})
            if caminho == "/top-categorias":
                return self._responder(200, list(dados.dashboard))
            if caminho == "/resumo":
                return self._responder(200, dados.resumo)
            return self._responder(404, {"erro": f"caminho nao encontrado: {caminho}"})

        def do_GET(self):
            self._roteia()

        def _nao_permitido(self):
            self._responder(405, {"erro": f"metodo nao permitido: {self.command}"}, {"Allow": "GET"})

        do_POST = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = do_HEAD = _nao_permitido

    return Handler


def criar_servidor(diretorio: Path, porta: int = PORTA_PADRAO, host: str = "0.0.0.0") -> ThreadingHTTPServer:
    servidor = ThreadingHTTPServer((host, porta), criar_handler(carregar(diretorio)))
    servidor.daemon_threads = True
    return servidor


def executar(entrada: Path, saida: Optional[Path], opcoes: dict) -> None:
    servidor = criar_servidor(Path(entrada), int(opcoes.get("porta", PORTA_PADRAO)))
    print(f"api escutando em 0.0.0.0:{servidor.server_address[1]}", file=sys.stderr, flush=True)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()