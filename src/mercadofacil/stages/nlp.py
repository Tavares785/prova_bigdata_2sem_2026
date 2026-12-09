"""Estágio nlp — sentimento por léxico nas reviews."""
from __future__ import annotations

from pathlib import Path

from mercadofacil.io_utils import iter_jsonl, resolve_file, write_csv

POSITIVE = frozenset(
    "excelente adorei recomendo otima rapida satisfeito perfeito funcionou "
    "bem gostei muito bastante super qualidade".split()
)
NEGATIVE = frozenset(
    "pessimo quebrou nao ruim defeito horrivel decepcionado fraco perda".split()
)


def tokenize(text: str) -> list[str]:
    return text.split()


def classify(tokens: list[str]) -> str:
    pos = sum(1 for t in tokens if t in POSITIVE)
    neg = sum(1 for t in tokens if t in NEGATIVE)
    if pos > neg:
        return "pos"
    if neg > pos:
        return "neg"
    return "neu"


def analyze(reviews) -> list[tuple[str, int, str]]:
    rows = []
    for r in reviews:
        tokens = tokenize(r.get("text") or "")
        rows.append((r["review_id"], len(tokens), classify(tokens)))
    return sorted(rows, key=lambda t: t[0])


def run(input_path: Path, output_path: Path) -> None:
    src = resolve_file(input_path, "reviews.jsonl")
    write_csv(output_path, ["review_id", "tokens", "sentiment"], analyze(iter_jsonl(src)))
