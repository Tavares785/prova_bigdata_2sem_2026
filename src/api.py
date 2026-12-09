import argparse
import csv
import json
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote


def ler_csv(caminho):
    with open(caminho, newline="", encoding="utf-8") as arquivo:
        return list(csv.DictReader(arquivo))


def carregar_dados(pasta):
    pasta = Path(pasta)
    caminho = pasta / "revenue_by_category.csv"

    with open(caminho, newline="", encoding="utf-8") as arquivo:
        receitas = [
            {
                "category": linha["category"],
                "revenue": f'{Decimal(linha["revenue"]):.2f}',
            }
            for linha in csv.DictReader(arquivo)
        ]

    receitas.sort(key=lambda item: item["category"])
    return receitas


def carregar_arquivos(pasta):
    pasta = Path(pasta)
    obrigatorios = [
        "revenue_by_category.csv",
        "top_categories.csv",
        "dashboard_dataset.csv",
        "pipeline_summary.json",
    ]
    faltando = [nome for nome in obrigatorios if not (pasta / nome).is_file()]
    if faltando:
        raise FileNotFoundError("Arquivos ausentes: " + ", ".join(faltando))

    top = []
    for linha in ler_csv(pasta / "dashboard_dataset.csv"):
        top.append({
            "category": linha["category"],
            "revenue": f'{Decimal(linha["revenue"]):.2f}',
            "rank": int(linha["rank"]),
            "pct_share": f'{Decimal(linha["pct_share"]):.2f}',
        })
    top.sort(key=lambda item: item["rank"])

    with open(pasta / "pipeline_summary.json", encoding="utf-8") as arquivo:
        resumo = json.load(arquivo)

    return {
        "receitas": carregar_dados(pasta),
        "top": top,
        "resumo": resumo,
    }


def criar_handler(dados):
    class Handler(BaseHTTPRequestHandler):
        def responder_json(self, status, valor):
            corpo = json.dumps(
                valor, ensure_ascii=False, sort_keys=True
            ).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(corpo)

        def do_GET(self):
            caminho = unquote(self.path.split("?", 1)[0])

            if caminho == "/health":
                self.responder_json(200, {"status": "ok"})
            elif caminho == "/receita-por-categoria":
                self.responder_json(200, dados["receitas"])
            elif caminho.startswith("/receita-por-categoria/"):
                categoria = caminho[len("/receita-por-categoria/"):]
                item = next(
                    (r for r in dados["receitas"]
                     if r["category"] == categoria),
                    None,
                )
                if item is None:
                    self.responder_json(
                        404, {"erro": "Categoria não encontrada"}
                    )
                else:
                    self.responder_json(200, item)
            elif caminho == "/top-categorias":
                self.responder_json(200, dados["top"])
            elif caminho == "/resumo":
                self.responder_json(200, dados["resumo"])
            else:
                self.responder_json(404, {"erro": "Caminho não encontrado"})

        def metodo_nao_permitido(self):
            self.responder_json(405, {"erro": "Método não permitido"})

        do_POST = metodo_nao_permitido
        do_PUT = metodo_nao_permitido
        do_PATCH = metodo_nao_permitido
        do_DELETE = metodo_nao_permitido
        do_OPTIONS = metodo_nao_permitido
        do_HEAD = metodo_nao_permitido

    return Handler


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    servidor = None
    try:
        pasta = Path(args.input)
        if not pasta.is_dir():
            raise FileNotFoundError(f"Diretório não encontrado: {pasta}")

        dados = carregar_arquivos(pasta)
        servidor = ThreadingHTTPServer(
            ("0.0.0.0", args.port),
            criar_handler(dados),
        )
        print(f"API pronta em 0.0.0.0:{args.port}", flush=True)
        servidor.serve_forever()
    except KeyboardInterrupt:
        return 0
    except Exception as erro:
        print(f"ERRO: {erro}")
        return 1
    finally:
        if servidor is not None:
            servidor.server_close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
