"""Estágio stream: contagem de eventos por tipo com Spark Structured Streaming.

O arquivo events.jsonl é tratado como um fluxo: ele é fatiado em
micro-arquivos numa pasta de chegada (como um produtor publicando em
lotes), e o Spark consome essa pasta com readStream, um micro-arquivo por
gatilho (maxFilesPerTrigger=1). A agregação é com estado: a cada
micro-lote o Spark atualiza a contagem acumulada (outputMode "complete").

Com trigger(availableNow=True) a consulta processa tudo o que chegou e
termina sozinha; a saída é o resultado acumulado final.

Saída: event_counts.csv com event_type,count, ordenado por event_type.
"""

from __future__ import annotations

import logging
import tempfile
import uuid
from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql.types import DoubleType, LongType, StringType, StructField, StructType

from mercadofacil.saida import escrever_csv
from mercadofacil.spark_util import criar_sessao

LOG = logging.getLogger(__name__)

# Streaming de arquivos exige schema declarado (não há inferência).
SCHEMA_EVENTOS = StructType(
    [
        StructField("event_id", StringType()),
        StructField("user_id", LongType()),
        StructField("product_id", LongType()),
        StructField("event_type", StringType()),
        StructField("price", DoubleType()),
        StructField("ts", LongType()),
    ]
)

LINHAS_POR_MICROLOTE = 20


def fatiar_em_microlotes(entrada: Path, destino: Path, linhas_por_lote: int = LINHAS_POR_MICROLOTE) -> int:
    """Simula a chegada dos eventos: grava o JSONL em vários arquivos pequenos."""
    destino.mkdir(parents=True, exist_ok=True)
    num_lotes = 0
    lote: list[str] = []

    def gravar() -> None:
        nonlocal num_lotes, lote
        (destino / f"lote-{num_lotes:06d}.jsonl").write_text("".join(lote), encoding="utf-8")
        num_lotes += 1
        lote = []

    with open(entrada, encoding="utf-8") as arq:
        for linha in arq:
            if not linha.strip():
                continue
            lote.append(linha if linha.endswith("\n") else linha + "\n")
            if len(lote) == linhas_por_lote:
                gravar()
    if lote:
        gravar()
    return num_lotes


def contar_em_fluxo(spark: SparkSession, pasta_chegada: Path, pasta_checkpoint: Path) -> dict[str, int]:
    """Consome a pasta como fluxo e devolve a contagem acumulada por event_type."""
    fluxo = (
        spark.readStream.schema(SCHEMA_EVENTOS)
        .option("maxFilesPerTrigger", 1)
        .json(str(pasta_chegada))
    )
    contagem = fluxo.groupBy("event_type").count()

    # Nome único: permite rodar o estágio mais de uma vez na mesma sessão.
    nome_tabela = f"contagem_eventos_{uuid.uuid4().hex[:8]}"
    consulta = (
        contagem.writeStream.outputMode("complete")
        .format("memory")
        .queryName(nome_tabela)
        .option("checkpointLocation", str(pasta_checkpoint))
        .trigger(availableNow=True)
        .start()
    )
    consulta.awaitTermination()
    if consulta.exception() is not None:
        raise RuntimeError(f"falha na consulta de streaming: {consulta.exception()}")

    lotes = len(consulta.recentProgress)
    LOG.info("fluxo consumido em %d micro-lotes", lotes)

    # A tabela em memória guarda o resultado acumulado do último micro-lote.
    linhas = spark.sql(f"SELECT event_type, count FROM {nome_tabela}").collect()
    return {linha["event_type"]: int(linha["count"]) for linha in linhas if linha["event_type"] is not None}


def executar(entrada: Path, saida: Path) -> None:
    """Lê events.jsonl como fluxo e grava event_counts.csv."""
    spark = criar_sessao("stream")
    with tempfile.TemporaryDirectory(prefix="stream-") as tmp:
        pasta_chegada = Path(tmp) / "chegada"
        num_lotes = fatiar_em_microlotes(Path(entrada), pasta_chegada)
        LOG.info("%d micro-arquivos de chegada", num_lotes)
        if num_lotes == 0:
            contagens: dict[str, int] = {}
        else:
            contagens = contar_em_fluxo(spark, pasta_chegada, Path(tmp) / "checkpoint")
    linhas = sorted(contagens.items())
    escrever_csv(saida, ["event_type", "count"], linhas)
