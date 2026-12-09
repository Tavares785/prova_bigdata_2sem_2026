from pathlib import Path

import pyarrow.parquet as pq
import pytest

from scripts.gerar_features_por_lotes import gerar_features_em_lotes


ROOT = Path(__file__).resolve().parents[1]
AMOSTRA = ROOT / "data" / "amostra"


def test_gera_features_em_lotes_equivalentes_a_amostra(tmp_path):
    saida = tmp_path / "features.parquet"

    quantidade = gerar_features_em_lotes(
        AMOSTRA / "events.parquet",
        AMOSTRA / "products.parquet",
        saida,
        tamanho_lote=7,
    )

    assert quantidade == 60
    assert pq.read_table(saida).to_pylist() == pq.read_table(
        AMOSTRA / "features.parquet"
    ).to_pylist()


def test_rejeita_lote_invalido(tmp_path):
    with pytest.raises(ValueError, match="tamanho_lote"):
        gerar_features_em_lotes(
            AMOSTRA / "events.parquet",
            AMOSTRA / "products.parquet",
            tmp_path / "features.parquet",
            tamanho_lote=0,
        )
