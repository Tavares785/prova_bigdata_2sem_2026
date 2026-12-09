# Ambiente de execução da Parte A (MercadoFacil).
# Python 3.10 + JDK 17 + bibliotecas fixadas em requirements.txt.
#
# A imagem base é fixada em "bookworm" de propósito: a tag genérica
# python:3.10-slim passou a usar Debian trixie, que não tem pacote do JDK 17.
FROM python:3.10-slim-bookworm

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# JRE 17 headless (o Spark só precisa do runtime) e procps (o script
# spark-class usa "ps"). Limpa as listas do apt para reduzir a imagem.
RUN apt-get update \
    && apt-get install -y --no-install-recommends openjdk-17-jre-headless procps \
    && rm -rf /var/lib/apt/lists/* \
    && ln -s "$(dirname "$(dirname "$(readlink -f "$(command -v java)")")")" /opt/java

# Link independente de arquitetura (amd64 ou arm64).
ENV JAVA_HOME=/opt/java \
    PYSPARK_PYTHON=python3 \
    PYSPARK_DRIVER_PYTHON=python3

WORKDIR /app

# Dependências antes do código: a camada do pip fica em cache entre builds.
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Proteção contra checkout no Windows (CRLF quebra o shebang) e bit de execução.
RUN sed -i 's/\r$//' run.sh && chmod +x run.sh

# Tudo o que o run.sh precisa já está na imagem: roda sem rede.
CMD ["./run.sh", "--help"]
