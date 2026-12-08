# Prova Final de Big Data (MercadoFacil): ambiente de execucao dos 11 estagios.
#
# Decisoes (detalhes em docs/DECISOES.md, secao "Ambiente Docker"):
#  - python:3.10-slim-bookworm: o `python:3.10-slim` atual e Debian 13 (trixie), onde o
#    pacote openjdk-17 nao existe. Em bookworm o candidato e 17.0.x.
#  - openjdk-17-jdk-headless: o README pede "JDK 17". O Spark so precisa do JRE, mas o JRE
#    nao traz o `javac`.
#  - procps: o launcher do PySpark chama `ps`.
#  - requirements.txt copiado e instalado antes do codigo, para aproveitar o cache de camadas.
#  - Em tempo de execucao nao ha rede nem credenciais AWS; so o build precisa de rede.
FROM python:3.10-slim-bookworm

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    JAVA_HOME=/usr/local/java17 \
    SPARK_LOCAL_IP=127.0.0.1 \
    PYSPARK_PYTHON=python

RUN apt-get update \
 && apt-get install -y --no-install-recommends openjdk-17-jdk-headless procps \
 && rm -rf /var/lib/apt/lists/* \
 && ln -s "$(dirname "$(dirname "$(readlink -f "$(command -v javac)")")")" "${JAVA_HOME}"

WORKDIR /app

COPY requirements.txt ./
RUN pip install -r requirements.txt

COPY . /app

# O bit de execucao e o fim de linha LF podem se perder em um clone feito no Windows.
RUN sed -i 's/\r$//' /app/run.sh && chmod +x /app/run.sh
