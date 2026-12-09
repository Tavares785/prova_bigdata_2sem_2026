"""Estágio stream — contagem de eventos por tipo com Spark Structured Streaming.

O arquivo ``events.jsonl`` é tratado como uma fonte que chega aos poucos: ele é
fatiado em vários arquivos dentro de um diretório "de chegada" e o Spark os lê
com ``readStream`` limitando a um arquivo por micro-lote
(``maxFilesPerTrigger=1``). A agregação ``groupBy(event_type).count()`` é
*stateful*: o estado (contagem acumulada) é mantido entre micro-lotes e
persistido no checkpoint. ``trigger(availableNow=True)`` consome tudo o que
existe e encerra a query; a saída é o estado final acumulado.
"""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from mercadofacil.io_utils import resolve_file, write_csv
from mercadofacil.spark_session import get_spark

LINES_PER_MICROBATCH = 20
QUERY_NAME = "event_counts_stream"


MAX_MICROBATCHES = 10


def _stage_arrivals(src: Path, landing: Path, min_lines_per_file: int) -> int:
    """Fatia o arquivo de origem em arquivos de chegada, simulando o fluxo.

    Lê em fluxo (linha a linha, sem carregar o arquivo inteiro). Cada arquivo tem
    pelo menos ``min_lines_per_file`` linhas, e o total fica em até ~10 arquivos:
    na amostra (60 eventos) são 3 micro-lotes; em escala (5 milhões), 10.
    """
    landing.mkdir(parents=True, exist_ok=True)
    with src.open("r", encoding="utf-8") as fh:
        total = sum(1 for ln in fh if ln.strip())
    per_file = max(min_lines_per_file, -(-total // MAX_MICROBATCHES))
    n_files, buffered, out = 0, 0, None
    with src.open("r", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            if out is None:
                out = (landing / f"part-{n_files:05d}.jsonl").open("w", encoding="utf-8")
            out.write(line if line.endswith("\n") else line + "\n")
            buffered += 1
            if buffered == per_file:
                out.close()
                out, buffered, n_files = None, 0, n_files + 1
    if out is not None:
        out.close()
        n_files += 1
    return n_files


def count_events_streaming(src: Path) -> list[tuple[str, int]]:
    from pyspark.sql.types import (DoubleType, LongType, StringType, StructField,
                                   StructType)

    spark = get_spark("stream")
    schema = StructType([
        StructField("event_id", StringType()),
        StructField("user_id", LongType()),
        StructField("product_id", LongType()),
        StructField("event_type", StringType()),
        StructField("price", DoubleType()),
        StructField("ts", LongType()),
    ])

    workdir = Path(tempfile.mkdtemp(prefix="mf_stream_"))
    try:
        landing = workdir / "landing"
        n_batches = _stage_arrivals(src, landing, LINES_PER_MICROBATCH)

        events = (
            spark.readStream.schema(schema)
            .option("maxFilesPerTrigger", 1)
            .json(str(landing))
        )
        counts = events.groupBy("event_type").count()

        query = (
            counts.writeStream.outputMode("complete")
            .format("memory")
            .queryName(QUERY_NAME)
            .option("checkpointLocation", str(workdir / "checkpoint"))
            .trigger(availableNow=True)
            .start()
        )
        query.awaitTermination()
        if query.exception() is not None:
            raise RuntimeError(f"falha na query de streaming: {query.exception()}")

        processed = sum(1 for p in query.recentProgress if p.get("numInputRows", 0) > 0)
        print(f"[stream] {n_batches} arquivos de chegada, {processed} micro-lotes com dados")

        rows = spark.sql(f"SELECT event_type, `count` FROM {QUERY_NAME}").collect()
        return sorted(
            ((r["event_type"], int(r["count"])) for r in rows if r["event_type"] is not None),
            key=lambda t: t[0],
        )
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def run(input_path: Path, output_path: Path) -> None:
    src = resolve_file(input_path, "events.jsonl")
    write_csv(output_path, ["event_type", "count"], count_events_streaming(src))
