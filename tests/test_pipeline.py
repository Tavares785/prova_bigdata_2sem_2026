"""Testes do estágio pipeline."""
import json
from collections import Counter

from conftest import AMOSTRA
from util_estagios import ler_csv, produtos, rodar

CHAVES = ["categorias_ranqueadas", "event_counts", "ml_accuracy", "products_por_categoria",
          "sentiment_counts", "top_category", "usuarios_com_receita"]


def encadeado(tmp_path):
    """Roda cada estágio isoladamente via run.sh, cada um lendo a saída do anterior."""
    t = tmp_path
    for est, ent, sai in [
        ("stream", AMOSTRA / "events.jsonl", "event_counts.csv"),
        ("nosql", AMOSTRA / "products.json", "catalog_query.json"),
        ("rdd", AMOSTRA / "events.jsonl", "revenue_by_user.csv"),
        ("sql", AMOSTRA, "revenue_by_category.csv"),
        ("dw", t / "revenue_by_category.csv", "top_categories.csv"),
        ("ml", AMOSTRA / "features.parquet", "ml_metrics.json"),
        ("nlp", AMOSTRA / "reviews.jsonl", "sentiment.csv"),
    ]:
        r = rodar(est, ent, t / sai)
        assert r.returncode == 0, (est, r.stderr)
    return t


def test_pipeline_igual_aos_estagios_encadeados(tmp_path):
    (tmp_path / "enc").mkdir()
    t = encadeado(tmp_path / "enc")
    saida = tmp_path / "pipeline_summary.json"
    r = rodar("pipeline", AMOSTRA, saida)
    assert r.returncode == 0, r.stderr
    obj = json.loads(saida.read_text(encoding="utf-8"))
    assert sorted(obj) == CHAVES
    assert obj["event_counts"] == {l[0]: int(l[1]) for l in ler_csv(t / "event_counts.csv")[1:]}
    assert obj["products_por_categoria"] == json.loads((t / "catalog_query.json").read_text())
    assert obj["usuarios_com_receita"] == len(ler_csv(t / "revenue_by_user.csv")) - 1
    top = ler_csv(t / "top_categories.csv")[1:]
    assert obj["categorias_ranqueadas"] == [l[0] for l in top]
    assert obj["top_category"] == top[0][0] == obj["categorias_ranqueadas"][0]
    assert obj["ml_accuracy"] == json.loads((t / "ml_metrics.json").read_text())["accuracy"]
    sent = Counter(l[2] for l in ler_csv(t / "sentiment.csv")[1:])
    assert obj["sentiment_counts"] == {"neg": sent["neg"], "neu": sent["neu"], "pos": sent["pos"]}
    assert list(obj["sentiment_counts"]) == ["neg", "neu", "pos"]
    assert obj["products_por_categoria"] == dict(Counter(p["category"] for p in produtos()))


def test_diretorio_incompleto_codigo_3(tmp_path):
    (tmp_path / "events.jsonl").write_text("", encoding="utf-8")
    assert rodar("pipeline", tmp_path, tmp_path / "o.json").returncode == 3


def test_entrada_arquivo_codigo_3(tmp_path):
    assert rodar("pipeline", AMOSTRA / "events.jsonl", tmp_path / "o.json").returncode == 3