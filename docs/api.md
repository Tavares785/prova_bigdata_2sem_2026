# API de consulta (estágio `api`)

Serviço HTTP somente leitura sobre as saídas dos estágios. Código: `src/mercadofacil/stages/api.py`. Testes: `tests/test_api.py`, que sobem o processo real pelo `run.sh` e fazem requisições HTTP. A justificativa de `http.server.ThreadingHTTPServer` está em `docs/DECISOES.md` (seção `api`).

## Como subir

```bash
# 1. gere as entradas (no container ou com o ambiente do Dockerfile)
./run.sh sql      --input data/amostra --output /tmp/api/revenue_by_category.csv
./run.sh dw       --input /tmp/api/revenue_by_category.csv --output /tmp/api/top_categories.csv
./run.sh viz      --input /tmp/api/top_categories.csv --output /tmp/api/dashboard_dataset.csv
./run.sh pipeline --input data/amostra --output /tmp/api/pipeline_summary.json

# 2. suba a API (primeiro plano, escuta em 0.0.0.0; Ctrl+C encerra)
./run.sh api --input /tmp/api              # porta padrão 8000
./run.sh api --input /tmp/api --port 8765  # outra porta
```

No Docker, publique a porta: `docker run --rm -p 8000:8000 -v "$PWD:/app" -w /app <imagem> ./run.sh api --input /tmp/api`.

* **Entrada:** um diretório com `revenue_by_category.csv`, `top_categories.csv`, `dashboard_dataset.csv` e `pipeline_summary.json`. Os quatro são lidos uma vez na inicialização. A API não escreve nada; o teste compara os bytes dos arquivos antes e depois.
* **Pronta:** responde em `/health` em 0,41 s, medido no container sem rede (EV-TST-13). O limite do README é 30 s.
* **Códigos de saída do processo:** 3 se o diretório não existir ou faltar algum arquivo; 2 para porta inválida (fora de 1 a 65535); 0 ao encerrar com Ctrl+C.

## Contrato

Todas as respostas são JSON UTF-8 (`Content-Type: application/json; charset=utf-8`), com chaves ordenadas e `Content-Length`. Valores monetários e percentuais são **texto com 2 casas**, como nos CSVs; `rank` é inteiro.

| Método e caminho | Status | Corpo |
|---|---|---|
| `GET /health` | 200 | `{"status": "ok"}` |
| `GET /receita-por-categoria` | 200 | lista de `{"category", "revenue"}` ordenada por `category` |
| `GET /receita-por-categoria/{categoria}` | 200 | `{"category", "revenue"}` |
| | 404 | `{"erro": "categoria nao encontrada: <categoria>"}` |
| `GET /top-categorias` | 200 | lista de `{"category", "pct_share", "rank", "revenue"}` (de `dashboard_dataset.csv`) ordenada por `rank` |
| `GET /resumo` | 200 | o conteúdo de `pipeline_summary.json` |
| qualquer outro caminho | 404 | `{"erro": "caminho nao encontrado: <caminho>"}` |
| `POST`, `PUT`, `DELETE`, `PATCH`, `OPTIONS`, `HEAD` em qualquer caminho | 405 | `{"erro": "metodo nao permitido: <METODO>"}`, com cabeçalho `Allow: GET` |

Detalhes:
* `{categoria}` é decodificado de URL (`/receita-por-categoria/eletr%C3%B4nicos` busca `eletrônicos`) e comparado exatamente, com maiúsculas e minúsculas.
* A query string é ignorada (`/health?x=1` responde como `/health`).
* `HEAD` responde 405 sem corpo, porque o contrato só permite `GET`.

## Exemplos reais

Saídas do estágio sobre a amostra, capturadas contra o processo em execução no container (`docs/evidencias/testes/api-exemplos.txt`, EV-TST-13):

```text
$ curl -s localhost:8000/health
{"status": "ok"}

$ curl -s localhost:8000/receita-por-categoria
[{"category": "eletronicos", "revenue": "679.58"}, {"category": "livros", "revenue": "885.52"}, {"category": "moda", "revenue": "251.16"}]

$ curl -s localhost:8000/receita-por-categoria/moda
{"category": "moda", "revenue": "251.16"}

$ curl -s -w ' %{http_code}\n' localhost:8000/receita-por-categoria/inexistente
{"erro": "categoria nao encontrada: inexistente"} 404

$ curl -s localhost:8000/top-categorias
[{"category": "livros", "pct_share": "48.76", "rank": 1, "revenue": "885.52"}, {"category": "eletronicos", "pct_share": "37.42", "rank": 2, "revenue": "679.58"}, {"category": "moda", "pct_share": "13.83", "rank": 3, "revenue": "251.16"}]

$ curl -s localhost:8000/resumo
{"categorias_ranqueadas": ["livros", "eletronicos", "moda"], "event_counts": {"add_to_cart": 14, "purchase": 6, "view": 40}, "ml_accuracy": 0.9444, "products_por_categoria": {"eletronicos": 4, "livros": 3, "moda": 3}, "sentiment_counts": {"neg": 10, "neu": 3, "pos": 2}, "top_category": "livros", "usuarios_com_receita": 6}

$ curl -s -w ' %{http_code}\n' localhost:8000/nada
{"erro": "caminho nao encontrado: /nada"} 404

$ curl -s -w ' %{http_code}\n' -X POST localhost:8000/health
{"erro": "metodo nao permitido: POST"} 405
```

Os exemplos acima foram executados com o cliente `http.client` do Python, porque o container da correção não tem `curl`. Os comandos `curl` são equivalentes e servem para uso no host. Em Python:

```python
import http.client, json
c = http.client.HTTPConnection("127.0.0.1", 8000)
c.request("GET", "/top-categorias")
print(json.loads(c.getresponse().read()))
```

## Concorrência

Cada requisição é atendida numa thread própria (`ThreadingHTTPServer`, `daemon_threads=True`). Os dados ficam numa estrutura imutável (`dataclass(frozen=True)` com tuplas), então as threads não precisam de trava. O teste `test_20_clientes_concorrentes` dispara 100 requisições com 20 clientes simultâneos e exige status 200 em todas.

## Limitações

Sem TLS, autenticação nem limite de taxa. O `http.server` não é indicado para produção (ver `DECISOES.md`). Para mudar os dados, é preciso reiniciar o processo.
