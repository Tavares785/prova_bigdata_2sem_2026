"""Confere cada estágio contra um cálculo independente, feito em Python puro."""
import csv
import json
from collections import Counter, defaultdict
from decimal import Decimal

from conftest import run_stage

POS = set("excelente adorei recomendo otima rapida satisfeito perfeito funcionou bem "
          "gostei muito bastante super qualidade".split())
NEG = set("pessimo quebrou nao ruim defeito horrivel decepcionado fraco perda".split())


def read_raw(path):
    return path.read_text(encoding="utf-8")


def read_rows(path):
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.reader(fh))


def assert_csv_format(path, header):
    raw = path.read_bytes()
    assert b"\r\n" not in raw, "quebra de linha deve ser \\n"
    assert raw.decode("utf-8").splitlines()[0] == ",".join(header)


def expected_revenue_by_category(events, products):
    cat = {p["product_id"]: p["category"] for p in products}
    acc = defaultdict(Decimal)
    for e in events:
        if e["event_type"] == "purchase" and e["product_id"] in cat:
            acc[cat[e["product_id"]]] += Decimal(str(e["price"]))
    return acc


# --- interface -------------------------------------------------------------
def test_estagio_desconhecido_retorna_erro(tmp_path, sample):
    assert run_stage("inexistente", sample, tmp_path / "x").returncode != 0


def test_entrada_inexistente_retorna_erro(tmp_path):
    assert run_stage("nlp", tmp_path / "nao_existe.jsonl", tmp_path / "x.csv").returncode != 0


# --- estágios -----------------------------------------------------------------
def test_wordcount(outputs, sample):
    path = outputs / "wordcount.csv"
    assert_csv_format(path, ["word", "count"])
    counts = Counter(read_raw(sample / "titles.txt").split())
    expected = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    assert read_rows(path)[1:] == [[w, str(c)] for w, c in expected]


def test_stream(outputs, events):
    path = outputs / "event_counts.csv"
    assert_csv_format(path, ["event_type", "count"])
    expected = sorted(Counter(e["event_type"] for e in events).items())
    assert read_rows(path)[1:] == [[t, str(c)] for t, c in expected]


def test_nosql(outputs, products):
    data = json.loads(read_raw(outputs / "catalog_query.json"))
    assert data == dict(Counter(p["category"] for p in products))
    assert list(data) == sorted(data)


def test_rdd(outputs, events):
    path = outputs / "revenue_by_user.csv"
    assert_csv_format(path, ["user_id", "revenue"])
    acc = defaultdict(Decimal)
    for e in events:
        if e["event_type"] == "purchase":
            acc[e["user_id"]] += Decimal(str(e["price"]))
    expected = [[str(u), f"{acc[u]:.2f}"] for u in sorted(acc)]
    assert read_rows(path)[1:] == expected


def test_sql(outputs, events, products):
    path = outputs / "revenue_by_category.csv"
    assert_csv_format(path, ["category", "revenue"])
    acc = expected_revenue_by_category(events, products)
    assert read_rows(path)[1:] == [[c, f"{acc[c]:.2f}"] for c in sorted(acc)]


def test_ml(outputs):
    data = json.loads(read_raw(outputs / "ml_metrics.json"))
    assert list(data) == ["accuracy"]
    assert 0.0 <= data["accuracy"] <= 1.0
    assert round(data["accuracy"], 4) == data["accuracy"]


def test_nlp(outputs, sample):
    path = outputs / "sentiment.csv"
    assert_csv_format(path, ["review_id", "tokens", "sentiment"])
    expected = []
    for line in read_raw(sample / "reviews.jsonl").splitlines():
        r = json.loads(line)
        toks = r["text"].split()
        p, n = sum(t in POS for t in toks), sum(t in NEG for t in toks)
        expected.append([r["review_id"], str(len(toks)), "pos" if p > n else "neg" if n > p else "neu"])
    assert read_rows(path)[1:] == sorted(expected)


def test_dw(outputs, events, products):
    path = outputs / "top_categories.csv"
    assert_csv_format(path, ["category", "revenue", "rank"])
    acc = expected_revenue_by_category(events, products)
    ranked = sorted(acc.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
    expected = [[c, f"{r:.2f}", str(i)] for i, (c, r) in enumerate(ranked, 1)]
    assert read_rows(path)[1:] == expected


def test_dw_desempate_e_menos_de_5(tmp_path):
    src = tmp_path / "revenue_by_category.csv"
    src.write_text("category,revenue\nb,10.00\na,10.00\nc,20.50\n", encoding="utf-8")
    out = tmp_path / "top.csv"
    assert run_stage("dw", src, out).returncode == 0
    assert read_rows(out)[1:] == [["c", "20.50", "1"], ["a", "10.00", "2"], ["b", "10.00", "3"]]


def test_viz(outputs):
    path = outputs / "dashboard_dataset.csv"
    assert_csv_format(path, ["category", "revenue", "rank", "pct_share"])
    top = read_rows(outputs / "top_categories.csv")[1:]
    total = sum(float(r[1]) for r in top)
    expected = [[c, f"{float(r):.2f}", k, f"{float(r) / total * 100:.2f}"] for c, r, k in top]
    assert read_rows(path)[1:] == expected


def test_pipeline(outputs, events):
    s = json.loads(read_raw(outputs / "pipeline_summary.json"))
    assert set(s) == {"event_counts", "products_por_categoria", "usuarios_com_receita",
                      "categorias_ranqueadas", "top_category", "ml_accuracy", "sentiment_counts"}
    assert s["event_counts"] == dict(Counter(e["event_type"] for e in events))
    assert s["products_por_categoria"] == json.loads(read_raw(outputs / "catalog_query.json"))
    assert s["usuarios_com_receita"] == len(read_rows(outputs / "revenue_by_user.csv")) - 1
    ranked = [r[0] for r in read_rows(outputs / "top_categories.csv")[1:]]
    assert s["categorias_ranqueadas"] == ranked
    assert s["top_category"] == ranked[0]
    assert s["ml_accuracy"] == json.loads(read_raw(outputs / "ml_metrics.json"))["accuracy"]
    sent = Counter(r[2] for r in read_rows(outputs / "sentiment.csv")[1:])
    assert s["sentiment_counts"] == {k: sent.get(k, 0) for k in ("neg", "neu", "pos")}
