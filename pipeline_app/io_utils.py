"""Leitura e escrita determinísticas dos artefatos locais."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Iterable, Mapping, Sequence


def write_csv(
    output_path: str | Path,
    header: Sequence[str],
    rows: Iterable[Sequence[object]],
) -> None:
    """Grava CSV UTF-8 com cabeçalho, sem índice e com LF."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as output_file:
        writer = csv.writer(output_file, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def read_jsonl(path: str | Path) -> list[dict]:
    """Lê registros JSONL e informa erros de sintaxe sem ignorar linhas."""
    records: list[dict] = []
    with Path(path).open(encoding="utf-8") as input_file:
        for line_number, line in enumerate(input_file, start=1):
            if line.strip():
                try:
                    value = json.loads(line)
                except json.JSONDecodeError as error:
                    raise ValueError(f"JSONL inválido na linha {line_number}: {error}") from error
                if not isinstance(value, dict):
                    raise ValueError(f"A linha {line_number} precisa conter um objeto JSON.")
                records.append(value)
    return records


def write_json(
    output_path: str | Path,
    value: Mapping[str, object] | list[object],
) -> None:
    """Grava JSON UTF-8 com chaves ordenadas e quebra de linha final."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as output_file:
        json.dump(value, output_file, ensure_ascii=False, sort_keys=True, indent=2)
        output_file.write("\n")
