# Ambiente da Prova Final de Big Data — MercadoFacil
# Python 3.10 + JDK 17 + bibliotecas fixadas em requirements.txt.
# A imagem precisa funcionar SEM rede em tempo de execução: tudo é instalado aqui.
FROM python:3.10-slim-bookworm

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# JDK 17 (headless: o Spark não precisa de interface gráfica).
# procps fornece `ps`, usado pelos scripts de inicialização do Spark.
RUN apt-get update \
    && apt-get install -y --no-install-recommends openjdk-17-jre-headless procps \
    && rm -rf /var/lib/apt/lists/* \
    && ln -s "$(dirname "$(dirname "$(readlink -f "$(command -v java)")")")" /opt/java

ENV JAVA_HOME=/opt/java \
    PYSPARK_PYTHON=python3 \
    PYSPARK_DRIVER_PYTHON=python3 \
    SPARK_LOCAL_IP=127.0.0.1 \
    SPARK_LOCAL_HOSTNAME=localhost

WORKDIR /app

# Dependências primeiro (camada em cache enquanto requirements.txt não muda).
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
# Garante LF e permissão de execução mesmo se o clone veio do Windows com CRLF.
RUN find . -name '*.sh' -not -path './aws-lab/data/*' -exec sed -i 's/\r$//' {} + \
    && find . -name '*.sh' -not -path './aws-lab/data/*' -exec chmod +x {} +

CMD ["bash"]
