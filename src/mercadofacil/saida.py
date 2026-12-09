"""Leitura e escrita padronizadas, seguindo as regras gerais de saída.

- CSV em UTF-8, separador ",", cabeçalho, quebra de linha "\\n", sem índice.
- Monetários e percentuais com exatamente 2 casas (f"{x:.2f}").
- JSON em UTF-8 com chaves ordenadas.
"""

from __future__ import annotations

import csv
import json
import os
import tempfile
from pathlib import Path
from typing import Any, Iterable, Sequence


def fmt2(valor: float) -> str:
    """Formata um número com exatamente 2 casas decimais."""
    return f"{valor:.2f}"


def _escrita_atomica(caminho: Path, conteudo: str) -> None:
    """Grava num arquivo temporário e renomeia: nunca deixa saída pela metade."""
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=caminho.parent, prefix=f".{caminho.name}.")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as arq:
            arq.write(conteudo)
        os.replace(tmp, caminho)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def escrever_csv(caminho: Path, cabecalho: Sequence[str], linhas: Iterable[Sequence[Any]]) -> None:
    """Grava CSV com cabeçalho e "\\n" como fim de linha."""
    from io import StringIO

    buffer = StringIO()
    escritor = csv.writer(buffer, delimiter=",", lineterminator="\n")
    escritor.writerow(cabecalho)
    escritor.writerows(linhas)
    _escrita_atomica(caminho, buffer.getvalue())


def ler_csv(caminho: Path) -> list[dict[str, str]]:
    """Lê um CSV com cabeçalho como lista de dicionários (valores em texto)."""
    with open(caminho, encoding="utf-8", newline="") as arq:
        return list(csv.DictReader(arq))


def para_json(obj: Any) -> str:
    """Serializa em JSON com chaves ordenadas, mantendo acentos."""
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + "\n"


def escrever_json(caminho: Path, obj: Any) -> None:
    """Grava JSON UTF-8 com chaves ordenadas."""
    _escrita_atomica(caminho, para_json(obj))


def ler_jsonl(caminho: Path) -> Iterable[dict[str, Any]]:
    """Itera sobre um arquivo JSON Lines, ignorando linhas em branco."""
    with open(caminho, encoding="utf-8") as arq:
        for linha in arq:
            if linha.strip():
                yield json.loads(linha)
