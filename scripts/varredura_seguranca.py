"""Varredura de segredos e de arquivos proibidos (EV-LOC-07) e conferência de hashes (tarefa 7.4).

Uso: python scripts/varredura_seguranca.py
* Procura padrões de credenciais AWS, tokens, chaves privadas e números de conta em
  todos os arquivos de texto que o git versionaria (respeita .gitignore via `git check-ignore`).
* Confere se tfvars, estado e plano do Terraform estão ignorados pelo git.
* Recalcula o SHA-256 de data/amostra/, gerar_dados.py e requirements.txt e compara com
  a linha de base registrada em docs/evidencias/local/hashes-baseline.txt.
"""
from __future__ import annotations

import hashlib
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PADROES = {
    "aws_access_key_id": re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b"),
    "aws_secret_em_atribuicao": re.compile(r"(?i)aws_secret_access_key\s*[=:]\s*['\"]?[A-Za-z0-9/+]{30,}"),
    "aws_session_token_em_atribuicao": re.compile(r"(?i)aws_session_token\s*[=:]\s*['\"]?[A-Za-z0-9/+=]{100,}"),
    "chave_privada": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "arn_com_conta_real": re.compile(r"arn:aws:[a-z0-9-]+:[a-z0-9-]*:(?!123456789012)\d{12}:"),
    "conta_aws_isolada": re.compile(r"(?i)(account|conta)[\"'\s:=]+(?!123456789012)\d{12}\b"),
}
IGNORAR_DIRS = {".git", ".venv", ".terraform", "__pycache__", ".pytest_cache", ".hypothesis", "_recuperado"}
EXT_BINARIAS = {".png", ".parquet", ".pyc", ".exe", ".zip", ".gz"}
PROIBIDOS = ["aws-lab/infra/terraform.tfvars", "aws-lab/infra/terraform.tfstate", "aws-lab/infra/tfplan",
             "aws-lab/infra/.terraform", "aws-lab/data"]


def ignorado(rel: str) -> bool:
    r = subprocess.run(["git", "-C", str(RAIZ), "check-ignore", "-q", rel])
    return r.returncode == 0


def main() -> int:
    achados = 0
    arquivos = 0
    print("## 1. padroes de segredo em arquivos versionaveis")
    for p in sorted(RAIZ.rglob("*")):
        if not p.is_file() or set(p.relative_to(RAIZ).parts) & IGNORAR_DIRS or p.suffix.lower() in EXT_BINARIAS:
            continue
        rel = p.relative_to(RAIZ).as_posix()
        if rel.startswith("aws-lab/data/") or ignorado(rel):
            continue
        if p.stat().st_size > 5_000_000:
            continue
        try:
            texto = p.read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            continue
        arquivos += 1
        if rel == "scripts/varredura_seguranca.py":
            continue
        for nome, rx in PADROES.items():
            for m in rx.finditer(texto):
                achados += 1
                linha = texto.count("\n", 0, m.start()) + 1
                print(f"ACHADO {nome}: {rel}:{linha}: {m.group(0)[:12]}…")
    print(f"arquivos_de_texto_verificados: {arquivos}; achados: {achados}")

    print("\n## 2. arquivos sensiveis ignorados pelo git")
    falhas = 0
    for rel in PROIBIDOS:
        existe = (RAIZ / rel).exists()
        ig = ignorado(rel)
        ok = ig or not existe
        falhas += 0 if ok else 1
        print(f"{rel}: existe={existe} ignorado_pelo_git={ig} -> {'OK' if ok else 'FALHA'}")
    print("dockerignore exclui tfvars/tfstate/tfplan/.venv:",
          all(x in (RAIZ / ".dockerignore").read_text(encoding="utf-8") for x in ("*.tfvars", "*.tfstate", "tfplan", ".venv")))

    print("\n## 3. hashes da amostra, do gerador e do requirements (tarefa 7.4)")
    base = (RAIZ / "docs/evidencias/local/hashes-baseline.txt").read_bytes().decode("utf-8")
    alvos = sorted((RAIZ / "data/amostra").iterdir()) + [RAIZ / "gerar_dados.py", RAIZ / "requirements.txt"]
    difs = 0
    for a in alvos:
        if not a.is_file() or a.name == ".gitkeep":
            continue
        h = hashlib.sha256(a.read_bytes()).hexdigest().upper()
        presente = h in base.upper()
        difs += 0 if presente else 1
        print(f"{a.relative_to(RAIZ).as_posix()}: {h} {'IGUAL a linha de base' if presente else 'DIFERENTE'}")
    print(f"\nresultado: achados={achados} falhas_gitignore={falhas} hashes_diferentes={difs}")
    return 0 if achados == 0 and falhas == 0 and difs == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
