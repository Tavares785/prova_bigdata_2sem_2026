"""Estágio nosql — catálogo modelado como coleção de documentos.

Modelo escolhido: **documentos** (estilo MongoDB). Cada produto é um documento
autocontido, com chave ``product_id``; a coleção mantém um índice primário por
``product_id`` e índices secundários opcionais. A contagem por categoria é uma
consulta de agregação (``$group`` + ``$sum``), executada pela própria coleção.

Também implementa o par parser/printer do catálogo, com a propriedade
``parse(print(parse(x))) == parse(x)``.
"""
from __future__ import annotations

import json
from collections import OrderedDict, defaultdict
from pathlib import Path
from typing import Any, Callable, Iterable

from mercadofacil.io_utils import resolve_file, write_json

FIELD_ORDER = ("product_id", "category", "brand", "price", "title")


# ---------------------------------------------------------------------------
# Parser / printer
# ---------------------------------------------------------------------------
def _normalize(doc: dict) -> "OrderedDict[str, Any]":
    return OrderedDict(
        (
            ("product_id", int(doc["product_id"])),
            ("category", str(doc["category"])),
            ("brand", str(doc["brand"])),
            ("price", float(doc["price"])),
            ("title", str(doc["title"])),
        )
    )


def parse(text: str) -> list["OrderedDict[str, Any]"]:
    """Converte o texto do catálogo (array JSON) em documentos normalizados.

    product_id -> int, price -> float, campos na ordem
    product_id, category, brand, price, title.
    """
    data = json.loads(text)
    if not isinstance(data, list):
        raise ValueError("o catálogo deve ser um array JSON de produtos")
    return [_normalize(d) for d in data]


def print_catalog(docs: Iterable[dict]) -> str:
    """Serializa documentos de volta para o formato de catálogo (array JSON)."""
    ordered = [OrderedDict((k, d[k]) for k in FIELD_ORDER) for d in docs]
    return json.dumps(ordered, ensure_ascii=False, indent=2) + "\n"


# ---------------------------------------------------------------------------
# Coleção de documentos
# ---------------------------------------------------------------------------
class DocumentCollection:
    """Coleção de documentos com índice primário e pipeline de agregação."""

    def __init__(self, name: str, primary_key: str):
        self.name = name
        self.primary_key = primary_key
        self._docs: dict[Any, dict] = {}
        self._indexes: dict[str, dict[Any, set]] = {}

    def create_index(self, field: str) -> None:
        index: dict[Any, set] = defaultdict(set)
        for pk, doc in self._docs.items():
            index[doc.get(field)].add(pk)
        self._indexes[field] = index

    def insert_many(self, docs: Iterable[dict]) -> int:
        n = 0
        for doc in docs:
            pk = doc[self.primary_key]
            if pk in self._docs:
                raise KeyError(f"chave duplicada em {self.name}: {pk}")
            self._docs[pk] = dict(doc)
            for field, index in self._indexes.items():
                index[doc.get(field)].add(pk)
            n += 1
        return n

    def find(self, flt: dict | None = None) -> list[dict]:
        flt = flt or {}
        return [d for d in self._docs.values() if all(d.get(k) == v for k, v in flt.items())]

    def aggregate(self, pipeline: list[dict]) -> list[dict]:
        """Subconjunto do pipeline de agregação: ``$match``, ``$group``, ``$sort``."""
        docs: list[dict] = list(self._docs.values())
        for stage in pipeline:
            (op, spec), = stage.items()
            docs = _STAGE_OPS[op](docs, spec)
        return docs


def _field_value(doc: dict, expr: Any) -> Any:
    if isinstance(expr, str) and expr.startswith("$"):
        return doc.get(expr[1:])
    return expr


def _op_match(docs: list[dict], spec: dict) -> list[dict]:
    return [d for d in docs if all(d.get(k) == v for k, v in spec.items())]


def _op_group(docs: list[dict], spec: dict) -> list[dict]:
    key_expr = spec["_id"]
    accumulators = {k: v for k, v in spec.items() if k != "_id"}
    groups: dict[Any, dict] = {}
    for doc in docs:
        key = _field_value(doc, key_expr)
        acc = groups.setdefault(key, {"_id": key, **{k: 0 for k in accumulators}})
        for out_field, op_spec in accumulators.items():
            (op, arg), = op_spec.items()
            if op != "$sum":
                raise ValueError(f"acumulador não suportado: {op}")
            acc[out_field] += _field_value(doc, arg)
    return list(groups.values())


def _op_sort(docs: list[dict], spec: dict) -> list[dict]:
    for field, direction in reversed(list(spec.items())):
        docs = sorted(docs, key=lambda d: d[field], reverse=direction < 0)
    return docs


_STAGE_OPS: dict[str, Callable[[list[dict], Any], list[dict]]] = {
    "$match": _op_match,
    "$group": _op_group,
    "$sort": _op_sort,
}


# ---------------------------------------------------------------------------
# Estágio
# ---------------------------------------------------------------------------
def load_catalog(text: str) -> DocumentCollection:
    products = DocumentCollection("products", primary_key="product_id")
    products.create_index("category")
    products.insert_many(parse(text))
    return products


def count_by_category(products: DocumentCollection) -> dict[str, int]:
    result = products.aggregate([
        {"$group": {"_id": "$category", "quantidade": {"$sum": 1}}},
        {"$sort": {"_id": 1}},
    ])
    return {r["_id"]: r["quantidade"] for r in result}


def run(input_path: Path, output_path: Path) -> None:
    src = resolve_file(input_path, "products.json")
    products = load_catalog(src.read_text(encoding="utf-8"))
    write_json(output_path, count_by_category(products))
