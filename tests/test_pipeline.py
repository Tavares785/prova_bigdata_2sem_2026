import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PIPELINE = ROOT / "src" / "pipeline.py"
AMOSTRA = ROOT / "data" / "amostra"
CHAVES = {
    "event_counts", "products_por_categoria", "usuarios_com_receita",
    "categorias_ranqueadas", "top_category", "ml_accuracy", "sentiment_counts",
}


def rodar(entrada, saida):
    return subprocess.run(
        [sys.executable, str(PIPELINE), "--input", str(entrada), "--output", str(saida)],
        capture_output=True, text=True,
    )


def test_sete_chaves_e_sentimentos(tmp_path):
    saida = tmp_path / "pipeline_summary.json"
    r = rodar(AMOSTRA, saida)
    assert r.returncode == 0, r.stderr
    resumo = json.loads(saida.read_text(encoding="utf-8"))
    assert set(resumo) == CHAVES
    assert set(resumo["sentiment_counts"]) == {"neg", "neu", "pos"}
    assert resumo["top_category"] == resumo["categorias_ranqueadas"][0]


def test_entrada_inexistente_falha(tmp_path):
    r = rodar(tmp_path / "nao_existe", tmp_path / "out.json")
    assert r.returncode != 0
