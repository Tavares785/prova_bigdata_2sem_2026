"""Copia um diretório de dados e injeta registros inválidos conhecidos.

O gerador produz dados limpos; para provar que as regras da silver funcionam, este
script acrescenta um caso de cada regra (documentadas em aws-lab/REGRAS_SILVER.md).

Uso: python aws-lab/scripts/injetar_sujeira.py <origem> <destino>
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

EVENTOS_SUJOS = [
    '{"event_id": "evt-sujo-json", "user_id": 1001, ',                                   # json_invalido
    {"event_id": None, "user_id": 1001, "product_id": 2000, "event_type": "view", "price": 10.0, "ts": 1704067200},  # nulo:event_id
    {"event_id": "evt-sujo-tipo", "user_id": "abc", "product_id": 2000, "event_type": "view", "price": 10.0, "ts": 1704067200},  # tipo_invalido:user_id
    {"event_id": "evt-sujo-dominio", "user_id": 1001, "product_id": 2000, "event_type": "refund", "price": 10.0, "ts": 1704067200},  # event_type_fora_do_dominio
    {"event_id": "evt-sujo-preco", "user_id": 1001, "product_id": 2000, "event_type": "purchase", "price": -5.0, "ts": 1704067200},  # preco_invalido
    {"event_id": "evt-sujo-produto", "user_id": 1001, "product_id": 999999, "event_type": "purchase", "price": 50.0, "ts": 1704067200},  # produto_inexistente
    {"event_id": "evt-000000000001", "user_id": 1014, "product_id": 2004, "event_type": "purchase", "price": 126.41, "ts": 1704067260},  # duplicado:event_id
]
PRODUTOS_SUJOS = [
    {"product_id": "xyz", "category": "casa", "brand": "acme", "price": 10.0, "title": "t"},   # tipo_invalido:product_id
    {"product_id": 2000, "category": "casa", "brand": "acme", "price": 10.0, "title": "dup"},  # duplicado:product_id_t
]
REVIEWS_SUJAS = [
    {"review_id": "rev-sujo-rating", "product_id": 2000, "rating": 9, "text": "ok"},  # rating_fora_da_faixa
]


def _append_jsonl(path: Path, records) -> None:
    with path.open("a", encoding="utf-8") as fh:
        for r in records:
            fh.write((r if isinstance(r, str) else json.dumps(r, ensure_ascii=False)) + "\n")


def main(src: str, dst: str) -> None:
    src_p, dst_p = Path(src), Path(dst)
    if dst_p.exists():
        shutil.rmtree(dst_p)
    shutil.copytree(src_p, dst_p)
    _append_jsonl(dst_p / "events.jsonl", EVENTOS_SUJOS)
    _append_jsonl(dst_p / "reviews.jsonl", REVIEWS_SUJAS)
    products = json.loads((dst_p / "products.json").read_text(encoding="utf-8"))
    products.extend(PRODUTOS_SUJOS)
    (dst_p / "products.json").write_text(json.dumps(products, ensure_ascii=False, indent=2) + "\n",
                                         encoding="utf-8")
    print(f"[sujeira] {len(EVENTOS_SUJOS)} eventos, {len(PRODUTOS_SUJOS)} produtos e "
          f"{len(REVIEWS_SUJAS)} reviews inválidos adicionados em {dst_p}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
