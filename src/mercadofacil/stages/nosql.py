"""Estágio ``nosql``: catálogo como coleção de documentos e contagem por categoria.

Implementação didática: modela cada produto como um documento (modelo de documentos) e
executa a contagem como agregação ``$group``/``$sum`` num motor mínimo próprio. Não usa
MongoDB nem outro banco NoSQL real, e não afirma equivalência com um.
Contém também o par parser/printer com ``parse(print(parse(x))) == parse(x)``.
"""
from __future__ import annotations

import json
from collections import OrderedDict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from ..io_utils import escrever_json, resolver_entrada

ARQUIVO_ENTRADA = "products.json"
CAMPOS = ("product_id", "category", "brand", "price", "title")


def normalizar_produto(bruto: Dict[str, Any]) -> "OrderedDict[str, Any]":
    """product_id -> int, price -> float, ordem de campos fixa."""
    faltando = [c for c in CAMPOS if c not in bruto]
    if faltando:
        raise ValueError(f"produto sem campos obrigatórios: {faltando}")
    return OrderedDict([
        ("product_id", int(bruto["product_id"])),
        ("category", bruto["category"]),
        ("brand", bruto["brand"]),
        ("price", float(bruto["price"])),
        ("title", bruto["title"]),
    ])


def parse(texto: str) -> List["OrderedDict[str, Any]"]:
    """Parser: texto JSON (array de produtos) -> lista de documentos normalizados."""
    dados = json.loads(texto)
    if not isinstance(dados, list):
        raise ValueError("o catálogo deve ser um array JSON")
    return [normalizar_produto(item) for item in dados]


def imprimir(produtos: Iterable[Dict[str, Any]]) -> str:
    """Printer: documentos -> JSON canônico (ordem de campos preservada)."""
    return json.dumps([normalizar_produto(p) for p in produtos], ensure_ascii=False, indent=2)


class Colecao:
    """Coleção de documentos em memória com agregação no estilo ``$group``/``$sum``."""

    def __init__(self, documentos: Iterable[Dict[str, Any]]):
        self.documentos = list(documentos)

    def aggregate(self, pipeline: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        docs: List[Dict[str, Any]] = self.documentos
        for etapa in pipeline:
            if "$group" not in etapa:
                raise ValueError(f"etapa não suportada: {list(etapa)}")
            spec = etapa["$group"]
            chave = spec["_id"]
            if not (isinstance(chave, str) and chave.startswith("$")):
                raise ValueError("_id deve ser um campo no formato '$campo'")
            campo = chave[1:]
            acumuladores = {k: v for k, v in spec.items() if k != "_id"}
            grupos: Dict[Any, Dict[str, Any]] = {}
            for doc in docs:
                g = grupos.setdefault(doc[campo], {"_id": doc[campo], **{k: 0 for k in acumuladores}})
                for nome, op in acumuladores.items():
                    if "$sum" not in op:
                        raise ValueError(f"acumulador não suportado: {op}")
                    arg = op["$sum"]
                    g[nome] += arg if isinstance(arg, (int, float)) else doc[arg[1:]]
            docs = list(grupos.values())
        return docs


def consulta_produtos_por_categoria(produtos: Iterable[Dict[str, Any]]) -> Dict[str, int]:
    resultado = Colecao(produtos).aggregate([{"$group": {"_id": "$category", "total": {"$sum": 1}}}])
    return {r["_id"]: r["total"] for r in resultado}


def executar(entrada: Path, saida: Optional[Path], opcoes: dict) -> None:
    arquivo = resolver_entrada(entrada, ARQUIVO_ENTRADA)
    produtos = parse(arquivo.read_bytes().decode("utf-8"))
    escrever_json(saida, consulta_produtos_por_categoria(produtos))