"""Interface de linha de comando dos estágios da prova."""

from __future__ import annotations

import argparse
from pathlib import Path

from . import stages
from .api_server import serve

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


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Pipeline de dados MercadoFacil.")
    parser.add_argument("stage", choices=STAGES, help="estágio a executar")
    parser.add_argument("--input", required=True, help="arquivo ou diretório de entrada")
    parser.add_argument("--output", help="arquivo de saída (não usado pela API)")
    parser.add_argument("--port", type=int, default=8000, help="porta HTTP da API")
    args = parser.parse_args(argv)
    if args.stage == "api":
        if args.output is not None:
            parser.error("o estágio api não aceita --output")
        if not 1 <= args.port <= 65535:
            parser.error("--port precisa estar entre 1 e 65535")
    elif args.output is None:
        parser.error("--output é obrigatório para este estágio")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    handlers = {
        "wordcount": stages.run_wordcount,
        "stream": stages.run_stream,
        "nosql": stages.run_nosql,
        "rdd": stages.run_rdd,
        "sql": stages.run_sql,
        "ml": stages.run_ml,
        "nlp": stages.run_nlp,
        "dw": stages.run_dw,
        "viz": stages.run_viz,
        "pipeline": stages.run_pipeline,
    }
    if args.stage == "api":
        serve(Path(args.input), port=args.port)
    else:
        handlers[args.stage](Path(args.input), Path(args.output))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
