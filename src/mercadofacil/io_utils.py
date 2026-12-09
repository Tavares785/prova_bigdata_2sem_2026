"""Leitura e escrita padronizadas, conforme as regras gerais de saída da prova.

- CSV: UTF-8, separador ``,``, cabeçalho, quebra de linha ``\\n``, sem índice.
- JSON: UTF-8, chaves ordenadas.
- Valores monetários/percentuais: exatamente 2 casas (``f"{x:.2f}"``).
"""
from __future__ import annotations

import csv
import json
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterable, Iterator, Sequence


def money(value: float | Decimal) -> str:
    """Formata com exatamente 2 casas decimais."""
    return f"{value:.2f}"


def write_csv(path: Path, header: Sequence[str], rows: Iterable[Sequence[Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, delimiter=",", lineterminator="\n")
        writer.writerow(header)
        for row in rows:
            writer.writerow(row)


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def dumps_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2)


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(dumps_json(obj))
        fh.write("\n")


def iter_jsonl(path: Path) -> Iterator[dict]:
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                yield json.loads(line)


def resolve_file(input_path: Path, name: str) -> Path:
    """Aceita tanto o arquivo em si quanto o diretório que o contém."""
    if input_path.is_dir():
        candidate = input_path / name
        if not candidate.exists():
            raise FileNotFoundError(f"{name} não encontrado em {input_path}")
        return candidate
    return input_path
