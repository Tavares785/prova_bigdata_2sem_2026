"""Interface de linha de comando dos 11 estagios.

Uso (README, secao 3)::

    ./run.sh <estagio> --input <caminho_entrada> --output <caminho_saida>
    ./run.sh api --input <diretorio> [--port <porta>]

Codigos de saida: 0 sucesso; 1 falha de execucao (inclui estagio ainda nao
implementado); 2 uso incorreto (estagio desconhecido, argumento ausente ou
invalido); 3 entrada inexistente.
"""
from __future__ import annotations

import argparse
import importlib
import importlib.util
import sys
import traceback
from pathlib import Path
from typing import Optional, Sequence

from .io_utils import (
    EntradaInexistente,
    ErroUso,
    EstagioNaoImplementado,
)

ESTAGIOS = (
    "wordcount",
    "stream",
    "nosql",
    "rdd",
    "sql",
    "ml",
    "nlp",
    "dw",
    "viz",
    "pipeline",
    "api",
)
PORTA_PADRAO = 8000

COD_SUCESSO = 0
COD_FALHA = 1
COD_USO = 2
COD_ENTRADA = 3

_PACOTE_ESTAGIOS = "mercadofacil.stages"


def _porta(texto: str) -> int:
    try:
        valor = int(texto)
    except ValueError:
        raise argparse.ArgumentTypeError(f"porta invalida: '{texto}'") from None
    if not 1 <= valor <= 65535:
        raise argparse.ArgumentTypeError(f"porta fora de 1 a 65535: {valor}")
    return valor


def construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="run.sh",
        allow_abbrev=False,
        description="Plataforma de dados da MercadoFacil (Prova Final de Big Data).",
    )
    sub = parser.add_subparsers(dest="estagio", metavar="<estagio>", required=True)
    for nome in ESTAGIOS:
        p = sub.add_parser(nome, allow_abbrev=False, help=f"executa o estagio {nome}")
        p.add_argument(
            "--input", dest="entrada", required=True, metavar="<caminho_entrada>",
            help="arquivo ou diretorio de entrada",
        )
        if nome == "api":
            p.add_argument(
                "--port", dest="porta", type=_porta, default=PORTA_PADRAO,
                metavar="<porta>", help=f"porta HTTP (padrao {PORTA_PADRAO})",
            )
        else:
            p.add_argument(
                "--output", dest="saida", required=True, metavar="<caminho_saida>",
                help="ARQUIVO de saida (um unico arquivo)",
            )
    return parser


def _validar_entrada(texto: str) -> Path:
    if not texto.strip():
        raise ErroUso("--input nao pode ser vazio")
    caminho = Path(texto).expanduser()
    if not caminho.exists():
        raise EntradaInexistente(f"entrada inexistente: '{texto}'")
    return caminho.resolve()


def _validar_saida(texto: str) -> Path:
    if not texto.strip():
        raise ErroUso("--output nao pode ser vazio")
    caminho = Path(texto).expanduser().resolve()
    if caminho.is_dir():
        raise ErroUso(f"--output deve ser um arquivo, mas '{texto}' e um diretorio")
    if caminho.parent.exists() and not caminho.parent.is_dir():
        raise ErroUso(f"o pai de --output nao e um diretorio: '{caminho.parent}'")
    return caminho


def _executar(estagio: str, entrada: Path, saida: Optional[Path], opcoes: dict) -> None:
    nome_modulo = f"{_PACOTE_ESTAGIOS}.{estagio}"
    if importlib.util.find_spec(nome_modulo) is None:
        raise EstagioNaoImplementado(
            f"o estagio '{estagio}' ainda nao esta implementado (Fase 4 da Spec)"
        )
    modulo = importlib.import_module(nome_modulo)
    funcao = getattr(modulo, "executar", None)
    if not callable(funcao):
        raise EstagioNaoImplementado(
            f"o modulo '{nome_modulo}' nao define executar(entrada, saida, opcoes)"
        )
    funcao(entrada, saida, opcoes)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = construir_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as encerramento:  # argparse sai com 2 (erro) ou 0 (--help)
        codigo = encerramento.code
        return codigo if isinstance(codigo, int) else COD_USO

    try:
        entrada = _validar_entrada(args.entrada)
        if args.estagio == "api":
            saida = None
            opcoes = {"porta": args.porta}
        else:
            saida = _validar_saida(args.saida)
            opcoes = {}
        _executar(args.estagio, entrada, saida, opcoes)
    except ErroUso as erro:
        print(f"erro de uso: {erro}", file=sys.stderr)
        return COD_USO
    except EntradaInexistente as erro:
        print(f"erro: {erro}", file=sys.stderr)
        return COD_ENTRADA
    except EstagioNaoImplementado as erro:
        print(f"erro: {erro}", file=sys.stderr)
        return COD_FALHA
    except KeyboardInterrupt:
        print("interrompido", file=sys.stderr)
        return 130
    except Exception as erro:  # qualquer falha de execucao vira codigo diferente de 0
        print(f"erro de execucao no estagio '{args.estagio}': {erro}", file=sys.stderr)
        traceback.print_exc(file=sys.stderr)
        return COD_FALHA
    return COD_SUCESSO


if __name__ == "__main__":
    sys.exit(main())
