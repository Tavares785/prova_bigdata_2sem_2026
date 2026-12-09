"""Despachante da Interface de Execução.

Cada estágio é um módulo em ``mercadofacil.stages`` com uma função
``run(input_path, output_path)``. Os módulos são importados sob demanda para que
estágios sem Spark (e a API) não paguem o custo de subir a JVM.
"""
from __future__ import annotations

import argparse
import importlib
import sys
import traceback
from pathlib import Path

STAGES = (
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

EXIT_OK = 0
EXIT_FAILURE = 1
EXIT_USAGE = 2


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="run.sh", description="Estágios da MercadoFacil")
    p.add_argument("stage", help=f"um de: {', '.join(STAGES)}")
    p.add_argument("--input", required=True, help="arquivo ou diretório de entrada")
    p.add_argument("--output", help="arquivo de saída (não usado pelo estágio api)")
    p.add_argument("--port", type=int, default=8000, help="porta da API (padrão 8000)")
    return p


def main(argv: list[str] | None = None) -> int:
    try:
        args = _parser().parse_args(argv)
    except SystemExit as exc:  # argparse encerra com 2 em erro de uso
        return EXIT_USAGE if exc.code else EXIT_OK

    if args.stage not in STAGES:
        print(f"erro: estágio desconhecido '{args.stage}'. Use um de: {', '.join(STAGES)}",
              file=sys.stderr)
        return EXIT_USAGE

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"erro: entrada inexistente: {input_path}", file=sys.stderr)
        return EXIT_USAGE

    try:
        if args.stage == "api":
            from mercadofacil.stages import api

            api.serve(input_path, port=args.port)
            return EXIT_OK

        if not args.output:
            print("erro: --output é obrigatório para este estágio", file=sys.stderr)
            return EXIT_USAGE

        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        module = importlib.import_module(f"mercadofacil.stages.{args.stage}")
        module.run(input_path, output_path)
    except KeyboardInterrupt:
        return EXIT_OK if args.stage == "api" else EXIT_FAILURE
    except Exception as exc:  # qualquer falha de execução => código != 0
        traceback.print_exc()
        print(f"erro ao executar '{args.stage}': {exc}", file=sys.stderr)
        return EXIT_FAILURE
    return EXIT_OK
