import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data" / "amostra"
RUN_SH = ROOT / "run.sh"

sys.path.insert(0, str(ROOT / "src"))


def run_stage(stage: str, inp: Path, out: Path | None = None) -> subprocess.CompletedProcess:
    cmd = ["bash", str(RUN_SH), stage, "--input", str(inp)]
    if out is not None:
        cmd += ["--output", str(out)]
    return subprocess.run(cmd, capture_output=True, text=True, timeout=600)


@pytest.fixture(scope="session")
def sample() -> Path:
    return SAMPLE


@pytest.fixture(scope="session")
def events(sample):
    with (sample / "events.jsonl").open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


@pytest.fixture(scope="session")
def products(sample):
    return json.loads((sample / "products.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def outputs(tmp_path_factory, sample):
    """Executa a cadeia completa uma vez pelo run.sh, como a correção faz."""
    d = tmp_path_factory.mktemp("outputs")
    steps = [
        ("wordcount", sample / "titles.txt", d / "wordcount.csv"),
        ("stream", sample / "events.jsonl", d / "event_counts.csv"),
        ("nosql", sample / "products.json", d / "catalog_query.json"),
        ("rdd", sample / "events.jsonl", d / "revenue_by_user.csv"),
        ("sql", sample, d / "revenue_by_category.csv"),
        ("ml", sample / "features.parquet", d / "ml_metrics.json"),
        ("nlp", sample / "reviews.jsonl", d / "sentiment.csv"),
        ("dw", d / "revenue_by_category.csv", d / "top_categories.csv"),
        ("viz", d / "top_categories.csv", d / "dashboard_dataset.csv"),
        ("pipeline", sample, d / "pipeline_summary.json"),
    ]
    for stage, inp, out in steps:
        proc = run_stage(stage, inp, out)
        assert proc.returncode == 0, f"{stage} falhou:\n{proc.stderr}"
        assert out.exists(), f"{stage} não gravou {out}"
    return d
