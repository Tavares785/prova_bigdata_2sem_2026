import importlib.util
import json
import shutil
from pathlib import Path

from pyspark.sql import SparkSession


ROOT = Path(__file__).resolve().parents[1]
ETL_PATH = ROOT / "aws-lab" / "job" / "etl.py"
SPEC = importlib.util.spec_from_file_location("mercadofacil_glue_etl", ETL_PATH)
ETL = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ETL)


def test_etl_quarantines_duplicate_and_invalid_events_and_writes_gold(tmp_path):
    raw = tmp_path / "raw"
    output = tmp_path / "processed"
    raw.mkdir()
    for name in (
        "products.json",
        "reviews.jsonl",
        "features.parquet",
    ):
        shutil.copy2(ROOT / "data" / "amostra" / name, raw / name)

    events_path = ROOT / "data" / "amostra" / "events.jsonl"
    lines = events_path.read_text(encoding="utf-8").splitlines()
    events = [json.loads(line) for line in lines]
    invalid = dict(events[0], event_id="evt-invalid", event_type="unknown", price=0)
    (raw / "events.jsonl").write_text(
        "\n".join(lines + [lines[0], json.dumps(invalid)]) + "\n",
        encoding="utf-8",
    )

    spark = (
        SparkSession.builder.appName("test-mercadofacil-glue-etl")
        .master("local[2]")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "2")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    try:
        summary = ETL.run_job(spark, str(raw), str(output))
        assert summary["events_validos"] == 59
        assert summary["registros_rejeitados"] == 3
        assert (
            spark.read.parquet(str(output / "quarentena" / "registros")).count()
            == 3
        )
        unpartitioned = spark.read.parquet(
            str(output / "gold" / "purchases_unpartitioned")
        )
        partitioned = spark.read.parquet(
            str(output / "gold" / "purchases_by_month")
        )
        assert unpartitioned.count() == partitioned.count()
        assert unpartitioned.count() == 6
    finally:
        spark.stop()
