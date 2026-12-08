"""Configuracao compartilhada da suite de testes."""
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
RUN_SH = RAIZ / "run.sh"
AMOSTRA = RAIZ / "data" / "amostra"

ESTAGIOS = (
    "wordcount", "stream", "nosql", "rdd", "sql", "ml", "nlp", "dw", "viz", "pipeline", "api",
)


@pytest.fixture(scope="session")
def raiz() -> Path:
    return RAIZ


@pytest.fixture(scope="session")
def run_sh() -> Path:
    return RUN_SH
