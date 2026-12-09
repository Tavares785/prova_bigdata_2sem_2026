"""Ponto de entrada chamado pelo run.sh.

Valida os argumentos, escolhe o módulo do estágio e converte qualquer falha
em código de saída diferente de 0.
"""

from __future__ import annotations

import argparse
import importlib
import logging
import sys
from pathlib import Path

from mercadofacil import ESTAGIOS

LOG = logging.getLogger("mercadofacil")

# Códigos de saída.
OK = 0
ERRO_EXECUCAO = 1
ERRO_USO = 2


def _montar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="run.sh",
        description="Executa um estágio do pipeline da MercadoFacil.",
    )
    parser.add_argument("estagio", choices=ESTAGIOS, help="nome do estágio")
    parser.add_argument("--input", required=True, type=Path, help="arquivo ou diretório de entrada")
    parser.add_argument("--output", type=Path, help="arquivo de saída (todos, exceto api)")
    parser.add_argument("--port", type=int, default=8000, help="porta HTTP (só api)")
    return parser


def _configurar_log() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        datefmt="%H:%M:%S",
        stream=sys.stderr,
    )
    # A biblioteca py4j é muito verbosa em INFO.
    logging.getLogger("py4j").setLevel(logging.WARNING)


def main(argv: list[str] | None = None) -> int:
    """Executa o estágio pedido e devolve o código de saída."""
    _configurar_log()
    args = _montar_parser().parse_args(argv)

    entrada: Path = args.input.expanduser()
    if not entrada.exists():
        LOG.error("entrada inexistente: %s", entrada)
        return ERRO_USO

    if args.estagio != "api" and args.output is None:
        LOG.error("o estágio %s exige --output", args.estagio)
        return ERRO_USO

    modulo = importlib.import_module(f"mercadofacil.estagios.{args.estagio}")
    try:
        if args.estagio == "api":
            modulo.executar(entrada, porta=args.port)
        else:
            saida: Path = args.output.expanduser()
            modulo.executar(entrada, saida)
            if not saida.is_file():
                LOG.error("o estágio terminou sem gravar %s", saida)
                return ERRO_EXECUCAO
            LOG.info("estágio %s concluído: %s", args.estagio, saida)
    except Exception:  # noqa: BLE001 - qualquer falha vira código != 0
        LOG.exception("falha no estágio %s", args.estagio)
        return ERRO_EXECUCAO
    finally:
        _encerrar_spark_se_usado()
    return OK


def _encerrar_spark_se_usado() -> None:
    """Para o Spark só se algum estágio o carregou (evita importar à toa)."""
    if "pyspark" in sys.modules:
        from mercadofacil.spark_util import encerrar_sessao

        encerrar_sessao()


if __name__ == "__main__":
    sys.exit(main())
