# API de consulta da MercadoFacil

Serviço HTTP **somente leitura** que expõe os resultados do pipeline. Ele lê
quatro arquivos na inicialização e responde em JSON (UTF-8, chaves ordenadas).
Não grava nada.

## Como subir

```bash
# 1. Gerar os arquivos de entrada (o pipeline pode guardar os intermediários)
PIPELINE_INTERMEDIARIOS=/tmp/api_dados \
  ./run.sh pipeline --input data/amostra --output /tmp/api_dados/pipeline_summary.json

# 2. Subir a API (primeiro plano; Ctrl+C ou SIGTERM encerra)
./run.sh api --input /tmp/api_dados              # porta 8000
./run.sh api --input /tmp/api_dados --port 9000  # outra porta
```

Também é possível montar o diretório rodando cada estágio: ele precisa conter
`revenue_by_category.csv` (estágio `sql`), `top_categories.csv` (`dw`),
`dashboard_dataset.csv` (`viz`) e `pipeline_summary.json` (`pipeline`).

No container:

```bash
docker build -t mercadofacil .
docker run --rm -p 8000:8000 -v /tmp/api_dados:/dados mercadofacil \
  ./run.sh api --input /dados        # acessível em http://localhost:8000
```

O servidor escuta em `0.0.0.0` e ficou pronto em **0,13 s** na medição de
`docs/scripts/exemplos_api.sh` (o limite do contrato é 30 s). Se faltar algum dos quatro arquivos, ou se o diretório não
existir, o processo termina com código diferente de 0 e a mensagem no stderr.

## Contrato

Todas as respostas têm `Content-Type: application/json; charset=utf-8`.

| Método e caminho | Status | Corpo |
|---|---|---|
| `GET /health` | 200 | `{"status": "ok"}` |
| `GET /receita-por-categoria` | 200 | lista de `{"category": str, "revenue": str}`, ordenada por `category` |
| `GET /receita-por-categoria/{categoria}` | 200 | `{"category": str, "revenue": str}` |
| | 404 | `{"erro": "categoria não encontrada: <categoria>"}` |
| `GET /top-categorias` | 200 | lista de `{"category": str, "pct_share": str, "rank": int, "revenue": str}`, ordenada por `rank` |
| `GET /resumo` | 200 | conteúdo de `pipeline_summary.json` |

Formatos:
- `revenue` e `pct_share` são **texto** com exatamente 2 casas (`"885.52"`),
  para não perder zeros à direita (`"7.50"`) na serialização de números.
- `rank` é inteiro.
- `{categoria}` pode vir codificada na URL (`/receita-por-categoria/eletr%C3%B4nicos`).
  A comparação é exata, com diferença de maiúsculas e minúsculas.
- Uma barra final é tolerada (`/health/`) e a query string é ignorada.

## Erros

| Situação | Status | Corpo |
|---|---|---|
| Caminho inexistente (qualquer método) | 404 | `{"erro": "caminho inexistente: <caminho>"}` |
| Categoria inexistente | 404 | `{"erro": "categoria não encontrada: <categoria>"}` |
| Método diferente de GET em rota existente (POST, PUT, DELETE, PATCH, HEAD...) | 405 | `{"erro": "método <M> não permitido; use GET"}` + cabeçalho `Allow: GET` |
| Requisição HTTP malformada | 400 | `{"erro": "..."}` |

## Exemplos reais (amostra, seed 42)

Gerados por `bash docs/scripts/exemplos_api.sh`, que roda o `pipeline` sobre
`data/amostra/` guardando os intermediários, sobe a API e faz as chamadas
abaixo. A saída completa fica em `docs/dados/api_exemplos.txt`. De cada resposta
aparecem só a linha de status, `Content-Type`, `Allow` (quando existe) e o
corpo.

```text
$ curl -s -i localhost:8000/health
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
{"status": "ok"}

$ curl -s -i localhost:8000/receita-por-categoria
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
[{"category": "eletronicos", "revenue": "679.58"}, {"category": "livros", "revenue": "885.52"}, {"category": "moda", "revenue": "251.16"}]

$ curl -s -i localhost:8000/receita-por-categoria/livros
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
{"category": "livros", "revenue": "885.52"}

$ curl -s -i localhost:8000/receita-por-categoria/xyz
HTTP/1.1 404 Not Found
Content-Type: application/json; charset=utf-8
{"erro": "categoria não encontrada: xyz"}

$ curl -s -i localhost:8000/top-categorias
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
[{"category": "livros", "pct_share": "48.76", "rank": 1, "revenue": "885.52"}, {"category": "eletronicos", "pct_share": "37.42", "rank": 2, "revenue": "679.58"}, {"category": "moda", "pct_share": "13.83", "rank": 3, "revenue": "251.16"}]

$ curl -s -i localhost:8000/resumo
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
{"categorias_ranqueadas": ["livros", "eletronicos", "moda"], "event_counts": {"add_to_cart": 14, "purchase": 6, "view": 40}, "ml_accuracy": 0.9444, "products_por_categoria": {"eletronicos": 4, "livros": 3, "moda": 3}, "sentiment_counts": {"neg": 10, "neu": 3, "pos": 2}, "top_category": "livros", "usuarios_com_receita": 6}

$ curl -s -i -X POST localhost:8000/resumo
HTTP/1.1 405 Method Not Allowed
Content-Type: application/json; charset=utf-8
Allow: GET
{"erro": "método POST não permitido; use GET"}

$ curl -s -i -X DELETE localhost:8000/top-categorias
HTTP/1.1 405 Method Not Allowed
Content-Type: application/json; charset=utf-8
Allow: GET
{"erro": "método DELETE não permitido; use GET"}

$ curl -s -i localhost:8000/nada
HTTP/1.1 404 Not Found
Content-Type: application/json; charset=utf-8
{"erro": "caminho inexistente: /nada"}

$ curl -s -i localhost:8000/health/?x=1
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
{"status": "ok"}
```

Em Python:

```python
import json, urllib.request
with urllib.request.urlopen("http://localhost:8000/top-categorias") as r:
    for linha in json.load(r):
        print(linha["rank"], linha["category"], linha["pct_share"] + "%")
```

## Lugar na arquitetura

No desenho de [`planejamento.md`](planejamento.md#5-arquitetura)
(`docs/img/arquitetura.png`), a API fica na camada de **consumo**: recebe os
4 arquivos de saída do processamento local e atende clientes HTTP (curl,
painel, scripts). Ela não fala com a AWS nem com o Spark e não escreve nada,
então pode ser reiniciada ou replicada sem reprocessar os dados. Em produção,
a mesma interface poderia ler a gold pelo Athena em vez de arquivos locais
(`DECISOES.md`, seção api).

## Concorrência e implementação

`ThreadingHTTPServer` (biblioteca padrão) atende cada conexão numa thread, então
um cliente lento não bloqueia os outros. Os dados são carregados uma vez e só
lidos depois, sem lock. A justificativa da escolha está em
[`DECISOES.md`](DECISOES.md#api). Os testes ficam em `tests/test_api.py`
(rotas, 404/405, UTF-8, 100 requisições concorrentes e subida via `run.sh` em
menos de 30 s).

Código: `src/mercadofacil/estagios/api.py`.
