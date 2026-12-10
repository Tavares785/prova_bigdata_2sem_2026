# API HTTP

Comando: `./run.sh api --input <diretorio> [--port 8000]`

Lê na inicialização `revenue_by_category.csv`, `top_categories.csv`, `dashboard_dataset.csv` e `pipeline_summary.json`. Só consulta.

| Endpoint | Resposta |
|---|---|
| GET /health | `{"status": "ok"}` |
| GET /receita-por-categoria | lista ordenada por category |
| GET /receita-por-categoria/{categoria} | objeto, ou 404 |
| GET /top-categorias | lista ordenada por rank |
| GET /resumo | conteúdo de pipeline_summary.json |

Caminho inexistente retorna 404 e método diferente de GET retorna 405, ambos com `{"erro": ...}`.
