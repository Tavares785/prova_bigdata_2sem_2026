"""Estágio ``stream``: contagem de eventos por ``event_type`` consumindo ``events.jsonl`` como fluxo.

Ferramenta: Spark Structured Streaming com fonte de arquivos. Um produtor divide
``events.jsonl`` em arquivos de lote numa pasta temporária (substituto local de um
tópico), e o ``readStream`` os consome com ``maxFilesPerTrigger=1``: cada arquivo vira um
micro-batch. A agregação ``groupBy(event_type).count()`` roda em modo ``complete`` e
acumula o total; a saída final é o acumulado depois de consumir todo o fluxo.
"""
from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Dict, Optional, Sequence

from ..io_utils import escrever_csv, ler_linhas, resolver_entrada
from ..spark_utils import criar_sessao

ARQUIVO_ENTRADA = "events.jsonl"
CABECALHO = ["event_type", "count"]
LINHAS_POR_LOTE = 10


def escrever_lotes(linhas: Sequence[str], pasta: Path, linhas_por_lote: int = LINHAS_POR_LOTE) -> int:
    """Produtor: grava as linhas não vazias em arquivos ``lote-NNNNN.jsonl``. Devolve o nº de lotes."""
    validas = [l for l in linhas if l.strip()]
    pasta.mkdir(parents=True, exist_ok=True)
    total = 0
    for inicio in range(0, len(validas), linhas_por_lote):
        bloco = validas[inicio:inicio + linhas_por_lote]
        (pasta / f"lote-{total:05d}.jsonl").write_text("\n".join(bloco) + "\n", encoding="utf-8")
        total += 1
    return total


def contar_em_fluxo(linhas: Sequence[str], spark=None, linhas_por_lote: int = LINHAS_POR_LOTE):
    """Consome ``linhas`` como fluxo. Devolve ``(contagens, info)`` com ``isStreaming`` e nº de micro-batches."""
    from pyspark.sql.types import LongType, DoubleType, StringType, StructField, StructType

    spark = spark or criar_sessao("mercadofacil-stream")
    esquema = StructType([
        StructField("event_id", StringType()),
        StructField("user_id", LongType()),
        StructField("product_id", LongType()),
        StructField("event_type", StringType()),
        StructField("price", DoubleType()),
        StructField("ts", LongType()),
    ])
    with tempfile.TemporaryDirectory(prefix="mf-stream-") as tmp:
        pasta = Path(tmp) / "fluxo"
        lotes = escrever_lotes(linhas, pasta, linhas_por_lote)
        fluxo = spark.readStream.schema(esquema).option("maxFilesPerTrigger", 1).json(str(pasta))
        contagem = fluxo.groupBy("event_type").count()
        nome = f"contagem_{abs(hash(tmp))}"
        consulta = (
            contagem.writeStream.outputMode("complete").format("memory").queryName(nome)
            .trigger(availableNow=True).start()
        )
        try:
            consulta.awaitTermination()
            batches = len([p for p in consulta.recentProgress if p.get("numInputRows", 0) > 0])
            linhas_res = spark.sql(f"SELECT event_type, count FROM {nome}").collect()
        finally:
            consulta.stop()
        info = {"isStreaming": bool(fluxo.isStreaming), "micro_batches": batches, "lotes": lotes}
    return {r["event_type"]: int(r["count"]) for r in linhas_res}, info


def executar(entrada: Path, saida: Optional[Path], opcoes: dict) -> None:
    arquivo = resolver_entrada(entrada, ARQUIVO_ENTRADA)
    contagens, _ = contar_em_fluxo(ler_linhas(arquivo))
    escrever_csv(saida, CABECALHO, sorted(contagens.items()))