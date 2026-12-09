"""Estágio pipeline: executa os estágios anteriores e resume os resultados.

Entrada: diretório bruto da amostra (events.jsonl, events.parquet,
products.json, products.parquet, reviews.jsonl, titles.txt, features.parquet).
Os estágios gravam as saídas num diretório temporário; o resumo é montado
lendo essas saídas, exatamente como a correção encadeia os estágios.

Saída: pipeline_summary.json.

Opcional: a variável de ambiente PIPELINE_INTERMEDIARIOS=<dir> guarda uma
cópia das saídas intermediárias (útil para subir a API depois).
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any, Callable

from mercadofacil.estagios import dw, ml, nlp, nosql, rdd, sql, stream, viz, wordcount
from mercadofacil.saida import escrever_json, ler_csv

LOG = logging.getLogger(__name__)

ARQUIVOS_BRUTOS: tuple[str, ...] = (
    "events.jsonl",
    "events.parquet",
    "products.json",
    "products.parquet",
    "reviews.jsonl",
    "titles.txt",
    "features.parquet",
)

SENTIMENTOS: tuple[str, ...] = ("neg", "neu", "pos")


def _plano(bruto: Path, tmp: Path) -> list[tuple[str, Callable[[Path, Path], None], Path, Path]]:
    """Lista (nome, função, entrada, saída) na ordem de dependência."""
    return [
        ("wordcount", wordcount.executar, bruto / "titles.txt", tmp / "wordcount.csv"),
        ("stream", stream.executar, bruto / "events.jsonl", tmp / "event_counts.csv"),
        ("nosql", nosql.executar, bruto / "products.json", tmp / "catalog_query.json"),
        ("rdd", rdd.executar, bruto / "events.jsonl", tmp / "revenue_by_user.csv"),
        ("sql", sql.executar, bruto, tmp / "revenue_by_category.csv"),
        ("ml", ml.executar, bruto / "features.parquet", tmp / "ml_metrics.json"),
        ("nlp", nlp.executar, bruto / "reviews.jsonl", tmp / "sentiment.csv"),
        ("dw", dw.executar, tmp / "revenue_by_category.csv", tmp / "top_categories.csv"),
        ("viz", viz.executar, tmp / "top_categories.csv", tmp / "dashboard_dataset.csv"),
    ]


def montar_resumo(tmp: Path) -> dict[str, Any]:
    """Lê as saídas dos estágios e monta o dicionário do resumo."""
    event_counts = {linha["event_type"]: int(linha["count"]) for linha in ler_csv(tmp / "event_counts.csv")}
    produtos = json.loads((tmp / "catalog_query.json").read_text(encoding="utf-8"))
    usuarios = len(ler_csv(tmp / "revenue_by_user.csv"))
    ranking = sorted(ler_csv(tmp / "top_categories.csv"), key=lambda linha: int(linha["rank"]))
    categorias = [linha["category"] for linha in ranking]
    acuracia = float(json.loads((tmp / "ml_metrics.json").read_text(encoding="utf-8"))["accuracy"])
    contagem = Counter(linha["sentiment"] for linha in ler_csv(tmp / "sentiment.csv"))

    return {
        "event_counts": event_counts,
        "products_por_categoria": produtos,
        "usuarios_com_receita": usuarios,
        "categorias_ranqueadas": categorias,
        "top_category": categorias[0] if categorias else None,
        "ml_accuracy": acuracia,
        "sentiment_counts": {s: int(contagem.get(s, 0)) for s in SENTIMENTOS},
    }


def executar(entrada: Path, saida: Path) -> None:
    """Roda todos os estágios sobre o diretório bruto e grava pipeline_summary.json."""
    bruto = Path(entrada)
    if not bruto.is_dir():
        raise NotADirectoryError(f"o estágio pipeline espera um diretório: {bruto}")
    faltando = [nome for nome in ARQUIVOS_BRUTOS if not (bruto / nome).exists()]
    if faltando:
        raise FileNotFoundError(f"arquivos ausentes em {bruto}: {faltando}")

    with tempfile.TemporaryDirectory(prefix="pipeline-") as pasta:
        tmp = Path(pasta)
        for nome, funcao, origem, destino in _plano(bruto, tmp):
            LOG.info("pipeline: executando %s", nome)
            funcao(origem, destino)
        resumo = montar_resumo(tmp)
        escrever_json(saida, resumo)

        intermediarios = os.environ.get("PIPELINE_INTERMEDIARIOS")
        if intermediarios:
            destino_dir = Path(intermediarios)
            destino_dir.mkdir(parents=True, exist_ok=True)
            for arquivo in tmp.iterdir():
                if arquivo.is_file():
                    shutil.copy2(arquivo, destino_dir / arquivo.name)
            resumo_copia = destino_dir / "pipeline_summary.json"
            if Path(saida).resolve() != resumo_copia.resolve():
                shutil.copy2(saida, resumo_copia)
            LOG.info("saídas intermediárias copiadas para %s", destino_dir)
