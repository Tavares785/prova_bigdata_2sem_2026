"""SparkSession local, configurada para o container (sem rede, poucos recursos)."""
from __future__ import annotations

import os
import socket
import tempfile
from pathlib import Path


def ensure_resolvable_hostname() -> None:
    """Evita esperas de DNS da JVM em container sem rede.

    Com ``--network none`` o hostname do container não resolve; a JVM (Spark e
    log4j chamam ``InetAddress.getLocalHost``) espera o timeout do DNS várias vezes
    por execução. Se o hostname não resolve, damos à JVM um arquivo de hosts próprio
    (``-Djdk.net.hosts.file``, JDK 9+) que o mapeia para 127.0.0.1. Em ambiente com
    rede funcional, nada muda.
    """
    os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")
    os.environ.setdefault("SPARK_LOCAL_HOSTNAME", "localhost")
    hostname = socket.gethostname()
    try:
        socket.gethostbyname(hostname)
        return
    except OSError:
        pass
    hosts = Path(tempfile.gettempdir()) / "mercadofacil_jvm_hosts"
    hosts.write_text(f"127.0.0.1 localhost {hostname}\n::1 localhost\n", encoding="utf-8")
    flag = f"-Djdk.net.hosts.file={hosts}"
    current = os.environ.get("JDK_JAVA_OPTIONS", "")
    if flag not in current:
        os.environ["JDK_JAVA_OPTIONS"] = f"{current} {flag}".strip()


def get_spark(app_name: str = "mercadofacil"):
    ensure_resolvable_hostname()
    from pyspark.sql import SparkSession

    spark = (
        SparkSession.builder.master("local[2]")
        .appName(app_name)
        .config("spark.ui.enabled", "false")
        .config("spark.ui.showConsoleProgress", "false")
        .config("spark.driver.host", "127.0.0.1")
        .config("spark.driver.bindAddress", "127.0.0.1")
        # A amostra é pequena: 200 partições de shuffle (padrão) só criam overhead.
        .config("spark.sql.shuffle.partitions", "4")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.streaming.forceDeleteTempCheckpointLocation", "true")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    return spark
