"""Números de docs/analise.md (EV-LOC-05): modelo, linha de base e sentimento × rating.

Uso: python scripts/metricas_analise.py data/amostra [aws-lab/data/pequeno ...]
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.metrics import accuracy_score, confusion_matrix, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
from mercadofacil.stages import ml, nlp  # noqa: E402


def modelo(base: Path) -> None:
    df = pd.read_parquet(base / "features.parquet")
    X, y = df[ml.FEATURES], df[ml.ROTULO]
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.3, random_state=42, shuffle=True)
    arv = DecisionTreeClassifier(random_state=42).fit(Xtr, ytr)
    pred = arv.predict(Xte)
    base_maj = DummyClassifier(strategy="most_frequent").fit(Xtr, ytr).predict(Xte)
    print(f"linhas: {len(df)}  treino: {len(Xtr)}  teste: {len(Xte)}")
    print(f"prevalencia_converteu_total: {y.mean():.4f}  no_teste: {yte.mean():.4f}")
    print(f"accuracy_arvore (estagio ml): {round(accuracy_score(yte, pred), 4)}  == ml.calcular_acuracia: {ml.calcular_acuracia(df)}")
    print(f"accuracy_linha_de_base_classe_majoritaria: {round(accuracy_score(yte, base_maj), 4)}")
    print(f"arvore precision(1): {precision_score(yte, pred, zero_division=0):.4f}  recall(1): {recall_score(yte, pred, zero_division=0):.4f}")
    print(f"matriz_confusao_arvore [[tn fp] [fn tp]]: {confusion_matrix(yte, pred, labels=[0, 1]).tolist()}")
    print(f"profundidade_arvore: {arv.get_depth()}  folhas: {arv.get_n_leaves()}")
    print(f"importancia_features: {dict(zip(ml.FEATURES, [round(float(v), 4) for v in arv.feature_importances_]))}")
    # vazamento: event_type_idx determina converteu
    if "event_type_idx" in df:
        tab = pd.crosstab(df["event_type_idx"], df["converteu"])
        print("crosstab event_type_idx x converteu:\n" + tab.to_string())
        Xv = df[ml.FEATURES + ["event_type_idx"]]
        a, b, c, d = train_test_split(Xv, y, test_size=0.3, random_state=42, shuffle=True)
        print(f"accuracy_com_event_type_idx (vazamento): {round(accuracy_score(d, DecisionTreeClassifier(random_state=42).fit(a, c).predict(b)), 4)}")


def sentimento(base: Path) -> None:
    reviews = [json.loads(l) for l in (base / "reviews.jsonl").read_bytes().decode("utf-8").splitlines() if l.strip()]
    tab = defaultdict(Counter)
    for r in reviews:
        tab[r["rating"]][nlp.classificar(r)[2]] += 1
    total = Counter()
    print("rating | neg | neu | pos | n | rating_medio_por_sentimento")
    for rating in sorted(tab):
        c = tab[rating]
        total.update(c)
        print(f"{rating} | {c['neg']} | {c['neu']} | {c['pos']} | {sum(c.values())}")
    for s in ("neg", "neu", "pos"):
        notas = [r["rating"] for r in reviews if nlp.classificar(r)[2] == s]
        media = sum(notas) / len(notas) if notas else float("nan")
        print(f"sentimento={s}: n={len(notas)} rating_medio={media:.2f}")
    # concordância: pos com rating>=4, neg com rating<=2, neu com 3
    def esperado(rt):
        return "pos" if rt >= 4 else "neg" if rt <= 2 else "neu"
    concord = sum(1 for r in reviews if nlp.classificar(r)[2] == esperado(r["rating"]))
    print(f"concordancia_sentimento_vs_faixa_de_rating: {concord}/{len(reviews)} = {concord / len(reviews):.4f}")
    nao_pos = [r for r in reviews if r["rating"] >= 4 and nlp.classificar(r)[2] == "neg"]
    print(f"reviews_rating>=4_classificadas_neg: {len(nao_pos)}")
    for r in nao_pos[:5]:
        print(f"  exemplo: rating={r['rating']} text={r['text']!r}")
    textos = Counter(r["text"] for r in reviews)
    print(f"textos_distintos: {len(textos)} de {len(reviews)}")
    for t, n in textos.most_common(12):
        print(f"  {n:>6}x  {nlp.sentimento(t.split())}  {t!r}")


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        b = Path(arg)
        print(f"## {b}\n### modelo")
        modelo(b)
        print("### sentimento x rating")
        sentimento(b)
        print()
