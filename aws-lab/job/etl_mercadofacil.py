"""Job ETL da MercadoFacil: raw -> silver (+ quarentena) -> gold.

O MESMO script roda em dois lugares, escolhidos pelos parâmetros:

* AWS Glue 4.0 (Spark 3.3, Python 3.10):
      --entrada s3://<bucket>/raw   --saida s3://<bucket>
* Local, no container da Parte A (sem AWS):
      python aws-lab/job/etl_mercadofacil.py --entrada <dir_raw> --saida <dir_saida>

Layout esperado em --entrada (igual ao que scripts/upload_raw.sh cria no S3):
    events/jsonl/events.jsonl   products/json/products.json   reviews/jsonl/reviews.jsonl

Saídas em --saida:
    silver/{events,products,reviews}/          Parquet tipado e validado
    quarentena/{events,products,reviews}/      rejeitados com a coluna "motivo"
    gold/receita_por_categoria/                tabela de negócio 1
    gold/funil_por_categoria/                  tabela de negócio 2
    relatorios/qualidade/                      contagem por base e motivo

As regras da silver estão documentadas em aws-lab/REGRAS_SILVER.md.
Só usa APIs que existem no Spark 3.3 (Glue 4.0).
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import datetime, timezone
from functools import reduce
from typing import Dict, List, Tuple

from pyspark.sql import Column, DataFrame, SparkSession, Window
from pyspark.sql import functions as F
from pyspark.sql import types as T

LOG = logging.getLogger("etl_mercadofacil")

# ---------------------------------------------------------------------------
# Domínio e limites
# ---------------------------------------------------------------------------

#: Valores aceitos em event_type (mesmo domínio do gerador e do enunciado).
TIPOS_EVENTO = ("view", "add_to_cart", "purchase")

#: Teto de sanidade para preços. O catálogo vai de 10 a 500 e o evento varia
#: +-10%; acima disso é erro de digitação/unidade, e o valor não cabe com
#: folga em DECIMAL(12,2).
PRECO_MAXIMO = 100_000

#: Faixa válida de rating.
RATING_MIN, RATING_MAX = 1, 5

#: Coluna onde o leitor JSON guarda linhas que não são JSON válido.
COL_CORROMPIDA = "_registro_corrompido"

#: Ordem de leitura, usada para manter a primeira ocorrência de duplicatas.
COL_ORDEM = "_ordem_leitura"

CAMPOS_EVENTOS = ["event_id", "user_id", "product_id", "event_type", "price", "ts"]
CAMPOS_PRODUTOS = ["product_id", "category", "brand", "price", "title"]
CAMPOS_REVIEWS = ["review_id", "product_id", "rating", "text"]

DINHEIRO = T.DecimalType(12, 2)


# ---------------------------------------------------------------------------
# Leitura (camada raw)
# ---------------------------------------------------------------------------


def _schema_texto(campos: List[str]) -> T.StructType:
    """Schema com todos os campos como texto.

    Ler tudo como string é proposital: se o leitor tipasse direto, um
    "abc" em price viraria null em silêncio e a silver não saberia distinguir
    "veio nulo" de "veio com tipo errado".
    """
    return T.StructType(
        [T.StructField(c, T.StringType(), True) for c in campos]
        + [T.StructField(COL_CORROMPIDA, T.StringType(), True)]
    )


def ler_json(spark: SparkSession, caminho: str, campos: List[str], multilinha: bool) -> DataFrame:
    """Lê JSON (Lines ou array) sem perder linhas malformadas."""
    df = (
        spark.read.schema(_schema_texto(campos))
        .option("mode", "PERMISSIVE")
        .option("columnNameOfCorruptRecord", COL_CORROMPIDA)
        .option("multiLine", multilinha)
        .json(caminho)
        .withColumn(COL_ORDEM, F.monotonically_increasing_id())
    )
    # O Spark proíbe consultas que usam só a coluna de registro corrompido
    # sobre o arquivo cru; com cache a restrição não se aplica.
    return df.cache()


# ---------------------------------------------------------------------------
# Predicados reutilizados pelas regras
# ---------------------------------------------------------------------------


def nulo_ou_vazio(coluna: str) -> Column:
    return F.col(coluna).isNull() | (F.trim(F.col(coluna)) == "")


def nao_inteiro(coluna: str) -> Column:
    """Texto preenchido que não é um inteiro (ex.: "abc", "12.5")."""
    return ~nulo_ou_vazio(coluna) & ~F.trim(F.col(coluna)).rlike(r"^-?[0-9]+$")


def nao_numerico(coluna: str) -> Column:
    """Texto preenchido que não converte para número (ex.: "doze")."""
    return ~nulo_ou_vazio(coluna) & F.trim(F.col(coluna)).cast("double").isNull()


def algum(condicoes: List[Column]) -> Column:
    return reduce(lambda a, b: a | b, condicoes)


def preco_invalido(coluna: str) -> Column:
    """Preço numérico, mas fora do que faz sentido: <= 0, NaN, infinito ou acima do teto."""
    valor = F.trim(F.col(coluna)).cast("double")
    return F.isnan(valor) | (valor <= 0) | (valor > PRECO_MAXIMO)


def classificar(df: DataFrame, regras: List[Tuple[str, Column]]) -> DataFrame:
    """Aplica as regras em ordem de prioridade e grava o primeiro motivo.

    motivo nulo = registro aceito. Cada registro recebe um único motivo
    (o da primeira regra violada), o que deixa a quarentena fácil de contar.
    """
    expr = None
    for motivo, condicao in regras:
        expr = F.when(condicao, F.lit(motivo)) if expr is None else expr.when(condicao, F.lit(motivo))
    return df.withColumn("motivo", expr.otherwise(F.lit(None).cast("string")))


def marcar_duplicatas(df: DataFrame, chave: str, motivo: str) -> DataFrame:
    """Entre os registros ainda aceitos, mantém a primeira ocorrência da chave.

    Os registros já rejeitados não "ocupam" a chave: se a primeira cópia for
    inválida e a segunda válida, a segunda é mantida.
    """
    janela = Window.partitionBy(chave).orderBy(F.col("motivo").isNotNull(), F.col(COL_ORDEM))
    return (
        df.withColumn("_n", F.row_number().over(janela))
        .withColumn(
            "motivo",
            F.when(F.col("motivo").isNull() & (F.col("_n") > 1), F.lit(motivo)).otherwise(F.col("motivo")),
        )
        .drop("_n")
    )


def marcar_produto_inexistente(df: DataFrame, produtos_validos: DataFrame) -> DataFrame:
    """Rejeita registros aceitos cujo product_id não está na silver de produtos."""
    ids = produtos_validos.select(F.col("product_id").alias("_pid_catalogo")).distinct()
    return (
        df.join(F.broadcast(ids), F.trim(F.col("product_id")).cast("long") == F.col("_pid_catalogo"), "left")
        .withColumn(
            "motivo",
            F.when(F.col("motivo").isNull() & F.col("_pid_catalogo").isNull(), F.lit("produto_inexistente")).otherwise(
                F.col("motivo")
            ),
        )
        .drop("_pid_catalogo")
    )


# ---------------------------------------------------------------------------
# Silver: classificação de cada base
# ---------------------------------------------------------------------------


def classificar_produtos(bruto: DataFrame) -> DataFrame:
    regras = [
        ("json_malformado", F.col(COL_CORROMPIDA).isNotNull()),
        ("campo_obrigatorio_nulo", algum([nulo_ou_vazio(c) for c in ("product_id", "category", "price")])),
        ("tipo_invalido", nao_inteiro("product_id") | nao_numerico("price")),
        ("preco_invalido", preco_invalido("price")),
    ]
    df = classificar(bruto, regras)
    return marcar_duplicatas(df, "product_id", "product_id_duplicado")


def tipar_produtos(aceitos: DataFrame) -> DataFrame:
    return aceitos.select(
        F.trim("product_id").cast("long").alias("product_id"),
        F.trim("category").alias("category"),
        F.trim("brand").alias("brand"),
        F.round(F.trim("price").cast("double"), 2).cast(DINHEIRO).alias("price"),
        F.col("title"),
    )


def classificar_eventos(bruto: DataFrame, produtos_validos: DataFrame) -> DataFrame:
    regras = [
        ("json_malformado", F.col(COL_CORROMPIDA).isNotNull()),
        ("campo_obrigatorio_nulo", algum([nulo_ou_vazio(c) for c in CAMPOS_EVENTOS])),
        (
            "tipo_invalido",
            nao_inteiro("user_id") | nao_inteiro("product_id") | nao_inteiro("ts") | nao_numerico("price"),
        ),
        # Sem normalizar maiúsculas: "PURCHASE" indica produtor fora do contrato.
        ("event_type_invalido", ~F.col("event_type").isin(*TIPOS_EVENTO)),
        ("preco_invalido", preco_invalido("price")),
        ("ts_invalido", F.trim(F.col("ts")).cast("long") < 0),
    ]
    df = classificar(bruto, regras)
    df = marcar_produto_inexistente(df, produtos_validos)
    return marcar_duplicatas(df, "event_id", "event_id_duplicado")


def tipar_eventos(aceitos: DataFrame) -> DataFrame:
    ts = F.trim("ts").cast("long")
    event_ts = F.timestamp_seconds(ts)
    return aceitos.select(
        F.col("event_id"),
        F.trim("user_id").cast("long").alias("user_id"),
        F.trim("product_id").cast("long").alias("product_id"),
        F.col("event_type"),
        F.round(F.trim("price").cast("double"), 2).cast(DINHEIRO).alias("price"),
        ts.alias("ts"),
        event_ts.alias("event_ts"),
        F.year(event_ts).alias("ano"),
        F.month(event_ts).alias("mes"),
    )


def classificar_reviews(bruto: DataFrame, produtos_validos: DataFrame) -> DataFrame:
    nota = F.trim(F.col("rating")).cast("double")
    regras = [
        ("json_malformado", F.col(COL_CORROMPIDA).isNotNull()),
        ("campo_obrigatorio_nulo", algum([nulo_ou_vazio(c) for c in ("review_id", "product_id", "rating")])),
        ("tipo_invalido", nao_inteiro("product_id") | nao_numerico("rating")),
        (
            "rating_fora_da_faixa",
            (nota != F.floor(nota)) | (nota < RATING_MIN) | (nota > RATING_MAX),
        ),
    ]
    df = classificar(bruto, regras)
    df = marcar_produto_inexistente(df, produtos_validos)
    return marcar_duplicatas(df, "review_id", "review_id_duplicado")


def tipar_reviews(aceitos: DataFrame) -> DataFrame:
    return aceitos.select(
        F.col("review_id"),
        F.trim("product_id").cast("long").alias("product_id"),
        F.trim("rating").cast("double").cast("int").alias("rating"),
        F.col("text"),
    )


def quarentena(classificado: DataFrame, campos: List[str], momento: str) -> DataFrame:
    """Registros rejeitados com os valores ORIGINAIS (texto) e o motivo."""
    return classificado.filter(F.col("motivo").isNotNull()).select(
        *campos,
        F.col(COL_CORROMPIDA).alias("registro_original"),
        F.col("motivo"),
        F.lit(momento).alias("dt_processamento"),
    )


# ---------------------------------------------------------------------------
# Gold
# ---------------------------------------------------------------------------


def gold_receita_por_categoria(eventos: DataFrame, produtos: DataFrame) -> DataFrame:
    """Mesma regra do estágio sql da Parte A: soma de events.price dos
    purchase, join com products por product_id, agrupado por category."""
    return (
        eventos.filter(F.col("event_type") == "purchase")
        .join(produtos.select("product_id", "category"), "product_id")
        .groupBy("category")
        .agg(F.sum("price").cast(T.DecimalType(18, 2)).alias("revenue"))
        .orderBy("category")
    )


def gold_funil_por_categoria(eventos: DataFrame, produtos: DataFrame) -> DataFrame:
    """Funil de conversão por categoria: onde a categoria perde o cliente."""

    def contar(tipo: str) -> Column:
        return F.sum(F.when(F.col("event_type") == tipo, 1).otherwise(0)).cast("long")

    agregado = (
        eventos.join(produtos.select("product_id", "category"), "product_id")
        .groupBy("category")
        .agg(
            contar("view").alias("views"),
            contar("add_to_cart").alias("add_to_cart"),
            contar("purchase").alias("purchases"),
            F.sum(F.when(F.col("event_type") == "purchase", F.col("price"))).alias("_receita"),
        )
    )

    def pct(numerador: str, denominador: str) -> Column:
        return F.when(
            F.col(denominador) > 0,
            F.round(F.col(numerador) / F.col(denominador) * 100, 2),
        ).cast(T.DecimalType(7, 2))

    return agregado.select(
        "category",
        "views",
        "add_to_cart",
        "purchases",
        pct("add_to_cart", "views").alias("taxa_carrinho_pct"),
        pct("purchases", "views").alias("taxa_conversao_pct"),
        F.when(F.col("purchases") > 0, F.round(F.col("_receita") / F.col("purchases"), 2))
        .cast(DINHEIRO)
        .alias("ticket_medio"),
    ).orderBy("category")


# ---------------------------------------------------------------------------
# Orquestração
# ---------------------------------------------------------------------------


def _gravar(df: DataFrame, caminho: str, particoes: List[str] | None = None, arquivos: int | None = None) -> None:
    if particoes:
        df = df.repartition(*particoes)
    elif arquivos:
        df = df.coalesce(arquivos)
    escrita = df.write.mode("overwrite").option("compression", "snappy")
    if particoes:
        escrita = escrita.partitionBy(*particoes)
    escrita.parquet(caminho)
    LOG.info("gravado %s", caminho)


def executar(spark: SparkSession, entrada: str, saida: str) -> Dict[str, Dict[str, int]]:
    """Roda as três camadas e devolve as contagens por base e motivo."""
    entrada, saida = entrada.rstrip("/"), saida.rstrip("/")
    momento = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    spark.conf.set("spark.sql.session.timeZone", "UTC")

    # raw: lidos exatamente como foram enviados.
    bruto_prod = ler_json(spark, f"{entrada}/products/json/", CAMPOS_PRODUTOS, multilinha=True)
    bruto_ev = ler_json(spark, f"{entrada}/events/jsonl/", CAMPOS_EVENTOS, multilinha=False)
    bruto_rev = ler_json(spark, f"{entrada}/reviews/jsonl/", CAMPOS_REVIEWS, multilinha=False)

    # silver: produtos primeiro, porque eventos e reviews checam o product_id.
    cls_prod = classificar_produtos(bruto_prod).cache()
    produtos = tipar_produtos(cls_prod.filter(F.col("motivo").isNull())).cache()

    cls_ev = classificar_eventos(bruto_ev, produtos).cache()
    eventos = tipar_eventos(cls_ev.filter(F.col("motivo").isNull())).cache()

    cls_rev = classificar_reviews(bruto_rev, produtos).cache()
    reviews = tipar_reviews(cls_rev.filter(F.col("motivo").isNull()))

    _gravar(produtos, f"{saida}/silver/products", arquivos=1)
    _gravar(eventos, f"{saida}/silver/events", particoes=["ano", "mes"])
    _gravar(reviews, f"{saida}/silver/reviews", arquivos=4)

    for nome, cls, campos in (
        ("products", cls_prod, CAMPOS_PRODUTOS),
        ("events", cls_ev, CAMPOS_EVENTOS),
        ("reviews", cls_rev, CAMPOS_REVIEWS),
    ):
        _gravar(quarentena(cls, campos, momento), f"{saida}/quarentena/{nome}", arquivos=1)

    # gold: lida da silver em memória (mesmos dados que foram gravados).
    _gravar(gold_receita_por_categoria(eventos, produtos), f"{saida}/gold/receita_por_categoria", arquivos=1)
    _gravar(gold_funil_por_categoria(eventos, produtos), f"{saida}/gold/funil_por_categoria", arquivos=1)

    # Relatório de qualidade: quantos registros de cada base por motivo.
    contagens: Dict[str, Dict[str, int]] = {}
    linhas = []
    for nome, cls in (("products", cls_prod), ("events", cls_ev), ("reviews", cls_rev)):
        por_motivo = {
            (r["motivo"] or "aceito"): int(r["count"]) for r in cls.groupBy("motivo").count().collect()
        }
        contagens[nome] = dict(sorted(por_motivo.items()))
        linhas += [(nome, motivo, qtd, momento) for motivo, qtd in contagens[nome].items()]
        LOG.info("qualidade %s: %s", nome, contagens[nome])
    relatorio = spark.createDataFrame(linhas, "base string, motivo string, quantidade long, dt_processamento string")
    relatorio.coalesce(1).write.mode("overwrite").option("header", True).csv(f"{saida}/relatorios/qualidade")

    return contagens


# ---------------------------------------------------------------------------
# Entrada: Glue ou local
# ---------------------------------------------------------------------------


def _argumentos(argv: List[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="ETL raw -> silver -> gold da MercadoFacil.")
    parser.add_argument("--entrada", required=True, help="prefixo raw (s3://... ou diretório local)")
    parser.add_argument("--saida", required=True, help="prefixo base das camadas (s3://... ou diretório local)")
    parser.add_argument("--JOB_NAME", default="etl-local", help="preenchido pelo Glue")
    # parse_known_args: o Glue acrescenta parâmetros próprios (--job-bookmark-option etc.).
    args, _ = parser.parse_known_args(argv)
    return args


def main(argv: List[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", stream=sys.stdout)
    args = _argumentos(sys.argv[1:] if argv is None else argv)

    try:
        # Disponível só dentro do Glue.
        from awsglue.context import GlueContext
        from awsglue.job import Job
        from pyspark.context import SparkContext

        glue = GlueContext(SparkContext.getOrCreate())
        spark, job = glue.spark_session, Job(glue)
        job.init(args.JOB_NAME, vars(args))
        LOG.info("executando no AWS Glue")
    except ImportError:
        os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")
        spark = (
            SparkSession.builder.appName("etl-mercadofacil-local")
            .master("local[*]")
            .config("spark.sql.shuffle.partitions", "4")
            .config("spark.ui.enabled", "false")
            # Container sem rede: não depende de resolver o nome da máquina.
            .config("spark.driver.host", "127.0.0.1")
            .config("spark.driver.bindAddress", "127.0.0.1")
            .config("spark.sql.session.timeZone", "UTC")
            .getOrCreate()
        )
        spark.sparkContext.setLogLevel("ERROR")
        job = None
        LOG.info("executando localmente (sem AWS)")

    contagens = executar(spark, args.entrada, args.saida)
    LOG.info("concluído: %s", contagens)
    if job is not None:
        job.commit()
    return 0


if __name__ == "__main__":
    sys.exit(main())
