# API de consulta da MercadoFacil

Serviço HTTP **somente leitura** que publica os resultados do pipeline. Ele lê os
arquivos uma vez na inicialização, mantém tudo em memória e só responde a consultas:
não recalcula nem grava nada.

## Como subir

```bash
# 1) gerar as saídas dos estágios (ou usar as de um diretório já pronto)
scripts/run_all.sh data/amostra out

# 2) subir a API (porta padrão 8000; escuta em 0.0.0.0, em primeiro plano)
./run.sh api --input out --port 8000
```

No container (sem rede externa, publicando só a porta da API):

```bash
docker build -t mercadofacil .
docker run --rm -v "$PWD/out:/app/out" mercadofacil scripts/run_all.sh
docker run --rm -p 8000:8000 -v "$PWD/out:/app/out" mercadofacil ./run.sh api --input out
```

O diretório de entrada precisa conter `revenue_by_category.csv`,
`top_categories.csv`, `dashboard_dataset.csv` e `pipeline_summary.json`. Se faltar
algum, o processo termina com código 1 e lista os arquivos ausentes. Ela fica pronta
em menos de 1 segundo, porque não sobe Spark. Para encerrar: `Ctrl+C` ou `SIGTERM`
(`docker stop`), ambos com saída limpa.

## Contrato

Todas as respostas são JSON em UTF-8 (`Content-Type: application/json; charset=utf-8`),
com **chaves ordenadas**. Valores monetários e percentuais vêm como **texto com 2
casas** (`"1234.50"`), o que preserva o valor exato e evita a perda de precisão de
números de ponto flutuante no cliente.

| Método | Caminho | 200 OK | Erros |
|---|---|---|---|
| GET | `/health` | `{"status": "ok"}` | — |
| GET | `/receita-por-categoria` | lista de `{"category", "revenue"}` ordenada por `category` | — |
| GET | `/receita-por-categoria/{categoria}` | um objeto `{"category", "revenue"}` | 404 se a categoria não existe |
| GET | `/top-categorias` | lista de `{"category", "pct_share", "rank", "revenue"}` ordenada por `rank` (`rank` inteiro) | — |
| GET | `/resumo` | conteúdo de `pipeline_summary.json` | — |

### Erros

| Situação | Status | Corpo |
|---|---|---|
| Caminho inexistente | 404 | `{"erro": "caminho '/x' não encontrado"}` |
| Categoria inexistente | 404 | `{"erro": "categoria 'x' não encontrada"}` |
| Método diferente de GET num caminho existente | 405 (+ cabeçalho `Allow: GET`) | `{"erro": "método POST não permitido; use GET"}` |

Detalhes:
- A barra final é ignorada (`/health/` equivale a `/health`).
- O nome da categoria é decodificado da URL (`%C3%A7` vira `ç`).
- A comparação de categoria diferencia maiúsculas de minúsculas, como nos dados.

## Exemplos

Os valores abaixo são da amostra (`data/amostra`, seed 42).

```bash
$ curl -s localhost:8000/health
{"status": "ok"}

$ curl -s localhost:8000/receita-por-categoria
[{"category": "casa", "revenue": "..."}, ...]

$ curl -s localhost:8000/receita-por-categoria/casa
{"category": "casa", "revenue": "..."}

$ curl -s -i localhost:8000/receita-por-categoria/brinquedos
HTTP/1.1 404 Not Found
Content-Type: application/json; charset=utf-8

{"erro": "categoria 'brinquedos' não encontrada"}

$ curl -s localhost:8000/top-categorias
[{"category": "...", "pct_share": "...", "rank": 1, "revenue": "..."}, ...]

$ curl -s localhost:8000/resumo
{"categorias_ranqueadas": [...], "event_counts": {...}, ...}

$ curl -s -i -X POST localhost:8000/health
HTTP/1.1 405 Method Not Allowed
Allow: GET

{"erro": "método POST não permitido; use GET"}
```

## Concorrência

O servidor usa `ThreadingHTTPServer`: cada conexão é atendida numa thread própria,
então uma requisição lenta não bloqueia as outras. Os dados são carregados antes de
o servidor aceitar conexões e nunca mudam depois (tuplas e `MappingProxyType`), por
isso as threads leem sem lock e sem risco de condição de corrida. O teste
`test_requisicoes_concorrentes` dispara 100 requisições por 20 clientes simultâneos.

## Testes

`tests/test_api.py` sobe a API como **processo separado** (via `run.sh`, numa porta
livre), espera o `/health` e verifica os 5 endpoints, 404, 405, ordenação das chaves e
concorrência:

```bash
docker run --rm --network none mercadofacil python3 -m pytest tests/test_api.py -q
```
