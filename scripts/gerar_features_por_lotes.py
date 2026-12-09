"""Gera features do Parquet de eventos sem materializar o dataset inteiro."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

TIPO_EVENTO_IDX = {"view": 0, "add_to_cart": 1, "purchase": 2}
COLUNAS_FEATURES = (
    "event_id",
    "price",
    "price_ratio",
    "event_type_idx",
    "user_bucket",
    "converteu",
)


def gerar_features_em_lotes(
    caminho_eventos: Path,
    caminho_produtos: Path,
    caminho_saida: Path,
    tamanho_lote: int = 100_000,
) -> int:
    """Deriva e grava as features em lotes, retornando a quantidade de linhas."""
    if tamanho_lote < 1:
        raise ValueError("tamanho_lote deve ser positivo")
    if caminho_saida.exists():
        raise FileExistsError(caminho_saida)

    produtos = pq.read_table(caminho_produtos, columns=["product_id", "price"])
    preco_por_produto = dict(
        zip(produtos["product_id"].to_pylist(), produtos["price"].to_pylist())
    )
    arquivo_eventos = pq.ParquetFile(caminho_eventos)
    caminho_temporario = caminho_saida.with_name(caminho_saida.name + ".tmp")
    if caminho_temporario.exists():
        raise FileExistsError(caminho_temporario)

    escritor = None
    quantidade = 0
    try:
        for lote in arquivo_eventos.iter_batches(
            batch_size=tamanho_lote,
            columns=[
                "event_id",
                "user_id",
                "product_id",
                "event_type",
                "price",
            ],
        ):
            dados = lote.to_pydict()
            linhas = []
            for indice, event_id in enumerate(dados["event_id"]):
                preco = float(dados["price"][indice])
                base = preco_por_produto.get(
                    dados["product_id"][indice], preco
                )
                tipo = dados["event_type"][indice]
                linhas.append(
                    {
                        "event_id": event_id,
                        "price": preco,
                        "price_ratio": round(preco / base, 4) if base else 0.0,
                        "event_type_idx": TIPO_EVENTO_IDX[tipo],
                        "user_bucket": int(dados["user_id"][indice]) % 10,
                        "converteu": int(tipo == "purchase"),
                    }
                )

            tabela = pa.Table.from_pandas(
                pd.DataFrame(linhas, columns=COLUNAS_FEATURES),
                preserve_index=False,
            )
            if escritor is None:
                escritor = pq.ParquetWriter(
                    caminho_temporario,
                    tabela.schema,
                    compression="snappy",
                )
            escritor.write_table(tabela)
            quantidade += len(linhas)

        if escritor is None:
            raise ValueError("o Parquet de eventos não contém linhas")
        escritor.close()
        escritor = None
        caminho_temporario.replace(caminho_saida)
    except Exception:
        if escritor is not None:
            escritor.close()
        caminho_temporario.unlink(missing_ok=True)
        raise

    return quantidade


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--eventos", type=Path, required=True)
    parser.add_argument("--produtos", type=Path, required=True)
    parser.add_argument("--saida", type=Path, required=True)
    parser.add_argument("--tamanho-lote", type=int, default=100_000)
    args = parser.parse_args()

    quantidade = gerar_features_em_lotes(
        args.eventos,
        args.produtos,
        args.saida,
        args.tamanho_lote,
    )
    print(f"Features gravadas: {quantidade}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
