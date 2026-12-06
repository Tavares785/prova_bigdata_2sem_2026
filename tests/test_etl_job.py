"""Job do Glue rodando localmente: regras da silver, quarentena e gold."""
import json
import subprocess
import sys
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest

from conftest import ROOT, SAMPLE

MOTIVOS_ESPERADOS = {
    "events": {"json_invalido", "nulo:event_id", "tipo_invalido:user_id",
               "event_type_fora_do_dominio", "preco_invalido", "produto_inexistente",
               "duplicado:event_id"},
    "products": {"tipo_invalido:product_id", "duplicado:product_id_t"},
    "reviews": {"rating_fora_da_faixa"},
}


@pytest.fixture(scope="module")
def lake(tmp_path_factory):
    base = tmp_path_factory.mktemp("etl")
    sujo = base / "sujo"
    subprocess.run([sys.executable, str(ROOT / "aws-lab/scripts/injetar_sujeira.py"),
                    str(SAMPLE), str(sujo)], check=True)
    out = base / "lake"
    proc = subprocess.run([sys.executable, str(ROOT / "aws-lab/job/etl_job.py"),
                           "--master", "local[2]", "--raw_path", str(sujo),
                           "--output_path", str(out)], capture_output=True, text=True, timeout=600)
    assert proc.returncode == 0, proc.stderr[-3000:]
    return out


def test_quarentena_tem_cada_motivo(lake):
    q = pd.read_parquet(lake / "quarentena")
    for tabela, esperados in MOTIVOS_ESPERADOS.items():
        motivos = set(q.loc[q["tabela"] == tabela, "motivo"])
        assert esperados <= motivos, f"{tabela}: faltou {esperados - motivos}"
    assert q["registro_original"].notna().all()


def test_silver_so_tem_validos(lake):
    ev = pd.read_parquet(lake / "silver" / "events")
    n_amostra = sum(1 for _ in (SAMPLE / "events.jsonl").open(encoding="utf-8"))
    assert len(ev) == n_amostra
    assert ev["event_id"].is_unique
    assert set(ev["event_type"].astype(str)) <= {"view", "add_to_cart", "purchase"}
    assert (ev["price"].astype(float) > 0).all()
    prod = pd.read_parquet(lake / "silver" / "products")
    assert prod["product_id"].is_unique
    # a cópia duplicada (category "casa") não substituiu o original
    original = json.loads((SAMPLE / "products.json").read_text(encoding="utf-8"))[0]
    assert prod.set_index("product_id").loc[original["product_id"], "category"] == original["category"]


def test_gold_receita_igual_regra_do_sql(lake):
    events = [json.loads(l) for l in (SAMPLE / "events.jsonl").open(encoding="utf-8")]
    cat = {p["product_id"]: p["category"]
           for p in json.loads((SAMPLE / "products.json").read_text(encoding="utf-8"))}
    acc = defaultdict(Decimal)
    for e in events:
        if e["event_type"] == "purchase":
            acc[cat[e["product_id"]]] += Decimal(str(e["price"]))
    gold = pd.read_parquet(lake / "gold" / "receita_por_categoria")
    got = {r.category: Decimal(str(r.revenue)) for r in gold.itertuples()}
    assert got == dict(acc)


def test_job_com_dados_limpos_quarentena_vazia(tmp_path):
    """Regressão: com dado limpo a quarentena é vazia e o job não pode falhar."""
    out = tmp_path / "lake"
    proc = subprocess.run([sys.executable, str(ROOT / "aws-lab/job/etl_job.py"),
                           "--master", "local[2]", "--raw_path", str(SAMPLE),
                           "--output_path", str(out)], capture_output=True, text=True, timeout=600)
    assert proc.returncode == 0, proc.stderr[-3000:]
    metricas = json.loads(next((out / "metricas").glob("part-*")).read_text(encoding="utf-8"))
    assert metricas["quarentena_total"] == 0
    assert metricas["silver_events"] == 60


def test_gold_tem_tabelas_de_negocio(lake):
    for t in ("receita_por_categoria", "funil_por_categoria", "receita_mensal"):
        assert len(pd.read_parquet(lake / "gold" / t)) > 0
