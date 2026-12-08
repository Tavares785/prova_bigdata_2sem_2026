"""Cria o esquema de docs/modelo-dimensional.sql em SQLite, carrega a amostra e roda a consulta.

Uso: python scripts/validar_modelo_dimensional.py [data/amostra]
Confere a receita da consulta contra o estágio sql (receita por categoria).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import sqlite3
import sys
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DDL = (RAIZ / "docs" / "modelo-dimensional.sql").read_text(encoding="utf-8")
CHAVE_PSEUDO = b"chave-de-teste-nao-usar-em-producao"
TIPOS = {"view": (1, 1), "add_to_cart": (2, 2), "purchase": (3, 3)}


def main(base: Path) -> int:
    esquema, consulta = DDL.split("-- @consulta")
    con = sqlite3.connect(":memory:")
    con.executescript(esquema)
    produtos = json.loads((base / "products.json").read_bytes().decode("utf-8"))
    eventos = [json.loads(l) for l in (base / "events.jsonl").read_bytes().decode("utf-8").splitlines() if l.strip()]
    reviews = [json.loads(l) for l in (base / "reviews.jsonl").read_bytes().decode("utf-8").splitlines() if l.strip()]

    sk_prod = {}
    for i, p in enumerate(produtos, start=1):
        sk_prod[p["product_id"]] = i
        con.execute("INSERT INTO dim_produto VALUES (?,?,?,?,?,?,?,?,?)",
                    (i, p["product_id"], p["category"], p["brand"], p["title"], str(p["price"]), "2024-01-01", None, 1))
    for nome, (sk, etapa) in TIPOS.items():
        con.execute("INSERT INTO dim_tipo_evento VALUES (?,?,?)", (sk, nome, etapa))
    sk_user, sk_tempo = {}, set()
    for e in eventos:
        ref = hmac.new(CHAVE_PSEUDO, str(e["user_id"]).encode(), hashlib.sha256).hexdigest()[:32]
        if ref not in sk_user:
            sk_user[ref] = len(sk_user) + 1
            con.execute("INSERT INTO dim_usuario VALUES (?,?)", (sk_user[ref], ref))
        d = datetime.fromtimestamp(e["ts"], tz=timezone.utc)
        skt = int(d.strftime("%Y%m%d%H"))
        if skt not in sk_tempo:
            sk_tempo.add(skt)
            dow = (d.weekday() + 1) % 7
            con.execute("INSERT INTO dim_tempo VALUES (?,?,?,?,?,?,?,?)",
                        (skt, d.date().isoformat(), d.year, d.month, d.day, d.hour, dow, int(dow in (0, 6))))
        receita = str(e["price"]) if e["event_type"] == "purchase" else "0"
        con.execute("INSERT INTO fato_evento VALUES (?,?,?,?,?,?,?,?,?)",
                    (e["event_id"], skt, sk_prod[e["product_id"]], sk_user[ref], TIPOS[e["event_type"]][0],
                     e["ts"], str(e["price"]), 1, receita))
    for r in reviews:
        con.execute("INSERT INTO fato_review VALUES (?,?,?,?,?)",
                    (r["review_id"], sk_prod[r["product_id"]], r["rating"], len(r["text"].split()), "neu"))

    for t in ("dim_tempo", "dim_produto", "dim_usuario", "dim_tipo_evento", "fato_evento", "fato_review"):
        print(f"{t}: {con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]} linhas")
    cur = con.execute(consulta)
    cols = [c[0] for c in cur.description]
    linhas = cur.fetchall()
    print("\n" + " | ".join(cols))
    for l in linhas:
        print(" | ".join(str(v) for v in l))

    # conferência independente da receita (mesma regra do estágio sql)
    cat = {p["product_id"]: p["category"] for p in produtos}
    esperado = defaultdict(Decimal)
    for e in eventos:
        if e["event_type"] == "purchase":
            esperado[cat[e["product_id"]]] += Decimal(str(e["price"]))
    obtido = {l[0]: Decimal(str(l[5])).quantize(Decimal("0.01")) for l in linhas}
    ok = all(obtido.get(c, Decimal(0)) == v for c, v in esperado.items())
    print(f"\nreceita_igual_ao_calculo_independente: {ok}  {dict(sorted((k, str(v)) for k, v in esperado.items()))}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "data" / "amostra"))
