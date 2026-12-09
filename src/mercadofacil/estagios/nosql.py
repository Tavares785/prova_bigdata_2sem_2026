"""Estágio nosql: catálogo como coleção de documentos + agregação.

O catálogo é modelado como no MongoDB: cada produto é um documento JSON
numa coleção, e a contagem por categoria é um pipeline de agregação
($group com $sum e depois $sort), executado por um mini motor de
documentos em memória (ColecaoDocumentos).

Também implementa o parser e o printer do catálogo, com a propriedade
parse(imprimir(parse(x))) == parse(x).

Saída: catalog_query.json, objeto {categoria: quantidade} com chaves ordenadas.
"""

from __future__ import annotations

import json
import logging
import math
from pathlib import Path
from typing import Any

from mercadofacil.saida import escrever_json

LOG = logging.getLogger(__name__)

# Ordem canônica dos campos de um documento de produto.
CAMPOS: tuple[str, ...] = ("product_id", "category", "brand", "price", "title")

Documento = dict[str, Any]


# ---------------------------------------------------------------------------
# Parser e printer
# ---------------------------------------------------------------------------


def normalizar_produto(bruto: dict[str, Any]) -> Documento:
    """Normaliza tipos e a ordem dos campos de um produto.

    product_id vira int, price vira float, category/brand/title viram str.
    Campos extras são mantidos depois dos canônicos, na ordem original.
    """
    faltando = [campo for campo in CAMPOS if campo not in bruto]
    if faltando:
        raise ValueError(f"produto sem os campos obrigatórios: {faltando}")

    preco = float(bruto["price"])
    if not math.isfinite(preco):
        raise ValueError(f"price inválido: {bruto['price']!r}")

    product_id = bruto["product_id"]
    if isinstance(product_id, float) and not product_id.is_integer():
        raise ValueError(f"product_id não inteiro: {product_id!r}")

    documento: Documento = {
        "product_id": int(product_id),
        "category": str(bruto["category"]),
        "brand": str(bruto["brand"]),
        "price": preco,
        "title": str(bruto["title"]),
    }
    for chave, valor in bruto.items():
        if chave not in documento:
            documento[chave] = valor
    return documento


def parse(texto: str) -> list[Documento]:
    """Converte o texto de products.json (array JSON) em documentos normalizados."""
    dados = json.loads(texto)
    if not isinstance(dados, list):
        raise ValueError("products.json deve conter um array JSON")
    return [normalizar_produto(item) for item in dados]


def imprimir(produtos: list[Documento]) -> str:
    """Converte documentos em texto JSON, preservando a ordem dos campos."""
    return json.dumps(produtos, ensure_ascii=False, indent=2) + "\n"


# ---------------------------------------------------------------------------
# Mini banco de documentos
# ---------------------------------------------------------------------------


class ColecaoDocumentos:
    """Coleção de documentos em memória com um subconjunto do aggregate do MongoDB.

    Suporta os estágios $match (igualdade), $group (com acumulador $sum)
    e $sort, suficientes para consultas de contagem e soma por chave.
    """

    def __init__(self, nome: str) -> None:
        self.nome = nome
        self._documentos: list[Documento] = []

    def inserir_muitos(self, documentos: list[Documento]) -> None:
        """Equivalente ao insertMany: guarda cópias dos documentos."""
        self._documentos.extend(dict(doc) for doc in documentos)

    def __len__(self) -> int:
        return len(self._documentos)

    def agregar(self, pipeline: list[dict[str, Any]]) -> list[Documento]:
        """Executa um pipeline de agregação, estágio por estágio."""
        resultado = [dict(doc) for doc in self._documentos]
        for estagio in pipeline:
            if len(estagio) != 1:
                raise ValueError(f"estágio de agregação inválido: {estagio}")
            operador, especificacao = next(iter(estagio.items()))
            if operador == "$match":
                resultado = self._match(resultado, especificacao)
            elif operador == "$group":
                resultado = self._group(resultado, especificacao)
            elif operador == "$sort":
                resultado = self._sort(resultado, especificacao)
            else:
                raise ValueError(f"operador não suportado: {operador}")
        return resultado

    @staticmethod
    def _valor(documento: Documento, expressao: Any) -> Any:
        """Resolve "$campo" para o valor do campo; constantes ficam como estão."""
        if isinstance(expressao, str) and expressao.startswith("$"):
            return documento.get(expressao[1:])
        return expressao

    @staticmethod
    def _match(documentos: list[Documento], filtro: dict[str, Any]) -> list[Documento]:
        return [d for d in documentos if all(d.get(k) == v for k, v in filtro.items())]

    def _group(self, documentos: list[Documento], spec: dict[str, Any]) -> list[Documento]:
        acumuladores = {k: v for k, v in spec.items() if k != "_id"}
        grupos: dict[Any, Documento] = {}
        for doc in documentos:
            chave = self._valor(doc, spec["_id"])
            grupo = grupos.setdefault(chave, {"_id": chave, **{k: 0 for k in acumuladores}})
            for campo, acumulador in acumuladores.items():
                (operador, expressao), = acumulador.items()
                if operador != "$sum":
                    raise ValueError(f"acumulador não suportado: {operador}")
                grupo[campo] += self._valor(doc, expressao)
        return list(grupos.values())

    @staticmethod
    def _sort(documentos: list[Documento], spec: dict[str, int]) -> list[Documento]:
        # Ordenações estáveis aplicadas da última chave para a primeira.
        for campo, direcao in reversed(list(spec.items())):
            documentos = sorted(documentos, key=lambda d: d[campo], reverse=direcao < 0)
        return documentos


# Consulta: quantidade de produtos por categoria.
PIPELINE_POR_CATEGORIA: list[dict[str, Any]] = [
    {"$group": {"_id": "$category", "quantidade": {"$sum": 1}}},
    {"$sort": {"_id": 1}},
]


def contar_por_categoria(produtos: list[Documento]) -> dict[str, int]:
    """Carrega o catálogo numa coleção e executa a agregação por categoria."""
    catalogo = ColecaoDocumentos("catalogo")
    catalogo.inserir_muitos(produtos)
    resultado = catalogo.agregar(PIPELINE_POR_CATEGORIA)
    return {grupo["_id"]: grupo["quantidade"] for grupo in resultado}


def executar(entrada: Path, saida: Path) -> None:
    """Lê products.json e grava catalog_query.json."""
    produtos = parse(Path(entrada).read_text(encoding="utf-8"))
    contagem = contar_por_categoria(produtos)
    LOG.info("%d produtos em %d categorias", len(produtos), len(contagem))
    escrever_json(saida, contagem)
