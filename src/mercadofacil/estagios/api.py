"""Estágio api: serviço HTTP de consulta, somente leitura.

Construído só com a biblioteca padrão (http.server.ThreadingHTTPServer):
o container da correção não tem rede para instalar Flask/FastAPI, e o
requirements.txt não traz nenhum framework web. O ThreadingHTTPServer
atende cada conexão numa thread, então requisições concorrentes não se
bloqueiam.

Os arquivos são lidos UMA vez, na inicialização, e as respostas ficam
prontas em memória (dados imutáveis -> leitura segura entre threads).
"""

from __future__ import annotations

import json
import logging
import signal
from dataclasses import dataclass
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

from mercadofacil.saida import fmt2, ler_csv

LOG = logging.getLogger(__name__)

ARQUIVOS: tuple[str, ...] = (
    "revenue_by_category.csv",
    "top_categories.csv",
    "dashboard_dataset.csv",
    "pipeline_summary.json",
)

PREFIXO_CATEGORIA = "/receita-por-categoria/"


@dataclass(frozen=True)
class DadosApi:
    """Respostas pré-calculadas a partir dos arquivos de entrada."""

    receitas: list[dict[str, str]]
    receita_por_nome: dict[str, dict[str, str]]
    top_categorias: list[dict[str, Any]]
    resumo: Any


def carregar_dados(diretorio: Path) -> DadosApi:
    """Lê e valida os 4 arquivos do diretório de entrada."""
    if not diretorio.is_dir():
        raise NotADirectoryError(f"a api espera um diretório: {diretorio}")
    faltando = [nome for nome in ARQUIVOS if not (diretorio / nome).is_file()]
    if faltando:
        raise FileNotFoundError(f"arquivos ausentes em {diretorio}: {faltando}")

    receitas = sorted(
        (
            {"category": linha["category"], "revenue": fmt2(float(linha["revenue"]))}
            for linha in ler_csv(diretorio / "revenue_by_category.csv")
        ),
        key=lambda item: item["category"],
    )
    top = sorted(
        (
            {
                "category": linha["category"],
                "revenue": fmt2(float(linha["revenue"])),
                "rank": int(linha["rank"]),
                "pct_share": fmt2(float(linha["pct_share"])),
            }
            for linha in ler_csv(diretorio / "dashboard_dataset.csv")
        ),
        key=lambda item: item["rank"],
    )
    # top_categories.csv também é lido para validar que o arquivo existe e é válido.
    ler_csv(diretorio / "top_categories.csv")
    resumo = json.loads((diretorio / "pipeline_summary.json").read_text(encoding="utf-8"))

    return DadosApi(
        receitas=receitas,
        receita_por_nome={item["category"]: item for item in receitas},
        top_categorias=top,
        resumo=resumo,
    )


def _corpo_json(obj: Any) -> bytes:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True).encode("utf-8")


class ManipuladorApi(BaseHTTPRequestHandler):
    """Roteia as requisições. Só GET é permitido."""

    server_version = "MercadoFacilApi/1.0"
    protocol_version = "HTTP/1.1"
    dados: DadosApi  # preenchido por criar_servidor()

    ROTAS_FIXAS = ("/health", "/receita-por-categoria", "/top-categorias", "/resumo")

    # -- utilitários ---------------------------------------------------------

    def _responder(self, status: HTTPStatus, obj: Any, extras: dict[str, str] | None = None) -> None:
        corpo = _corpo_json(obj)
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        for nome, valor in (extras or {}).items():
            self.send_header(nome, valor)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(corpo)

    def _caminho(self) -> str:
        """Caminho sem query string, decodificado e sem barra final."""
        caminho = unquote(urlsplit(self.path).path)
        if len(caminho) > 1:
            caminho = caminho.rstrip("/")
        return caminho

    def _rota_existe(self, caminho: str) -> bool:
        return caminho in self.ROTAS_FIXAS or (
            caminho.startswith(PREFIXO_CATEGORIA) and len(caminho) > len(PREFIXO_CATEGORIA)
        )

    # -- métodos HTTP ---------------------------------------------------------

    def do_GET(self) -> None:  # noqa: N802 - nome exigido pelo http.server
        caminho = self._caminho()
        if caminho == "/health":
            self._responder(HTTPStatus.OK, {"status": "ok"})
        elif caminho == "/receita-por-categoria":
            self._responder(HTTPStatus.OK, self.dados.receitas)
        elif caminho.startswith(PREFIXO_CATEGORIA) and self._rota_existe(caminho):
            categoria = caminho[len(PREFIXO_CATEGORIA):]
            item = self.dados.receita_por_nome.get(categoria)
            if item is None:
                self._responder(HTTPStatus.NOT_FOUND, {"erro": f"categoria não encontrada: {categoria}"})
            else:
                self._responder(HTTPStatus.OK, item)
        elif caminho == "/top-categorias":
            self._responder(HTTPStatus.OK, self.dados.top_categorias)
        elif caminho == "/resumo":
            self._responder(HTTPStatus.OK, self.dados.resumo)
        else:
            self._responder(HTTPStatus.NOT_FOUND, {"erro": f"caminho inexistente: {caminho}"})

    def _metodo_nao_permitido(self) -> None:
        caminho = self._caminho()
        if not self._rota_existe(caminho):
            self._responder(HTTPStatus.NOT_FOUND, {"erro": f"caminho inexistente: {caminho}"})
            return
        # Descarta o corpo enviado, para manter a conexão keep-alive consistente.
        tamanho = int(self.headers.get("Content-Length") or 0)
        if tamanho > 0:
            self.rfile.read(tamanho)
        self._responder(
            HTTPStatus.METHOD_NOT_ALLOWED,
            {"erro": f"método {self.command} não permitido; use GET"},
            {"Allow": "GET"},
        )

    def __getattr__(self, nome: str) -> Any:
        # http.server procura um método do_<VERBO>; qualquer verbo além de GET
        # (POST, PUT, DELETE, PATCH, HEAD, OPTIONS...) cai aqui e recebe 405.
        if nome.startswith("do_"):
            return self._metodo_nao_permitido
        raise AttributeError(nome)

    def send_error(self, code: int, message: str | None = None, explain: str | None = None) -> None:
        """Erros do próprio http.server (requisição malformada) também em JSON."""
        self.close_connection = True
        try:
            self._responder(HTTPStatus(code), {"erro": message or HTTPStatus(code).phrase}, {"Connection": "close"})
        except Exception:  # noqa: BLE001 - conexão já pode estar fechada
            pass

    def log_message(self, formato: str, *args: Any) -> None:
        LOG.info("%s - %s", self.address_string(), formato % args)


class ServidorApi(ThreadingHTTPServer):
    """Servidor com uma thread por conexão; threads não bloqueiam o encerramento."""

    daemon_threads = True
    allow_reuse_address = True


def criar_servidor(diretorio: Path, host: str = "0.0.0.0", porta: int = 8000) -> ServidorApi:
    """Carrega os dados e cria o servidor (ainda sem atender)."""
    dados = carregar_dados(Path(diretorio))
    manipulador = type("ManipuladorComDados", (ManipuladorApi,), {"dados": dados})
    return ServidorApi((host, porta), manipulador)


def executar(entrada: Path, porta: int = 8000) -> None:
    """Sobe a API em primeiro plano até receber SIGINT/SIGTERM."""
    servidor = criar_servidor(Path(entrada), "0.0.0.0", porta)

    def _parar(signum: int, _frame: Any) -> None:
        LOG.info("sinal %d recebido, encerrando a api", signum)
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, _parar)
    LOG.info("api pronta em http://0.0.0.0:%d (dados de %s)", porta, entrada)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()
        LOG.info("api encerrada")
