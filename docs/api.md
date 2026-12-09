# API local de consulta

## Inicialização

Execute os estágios para criar os quatro arquivos esperados no diretório de
resultados. Depois, inicie o serviço:

```bash
./run.sh api --input /caminho/para/resultados --port 8000
```

O processo escuta em `0.0.0.0` e permanece em primeiro plano. Encerre com
`Ctrl+C`. A API carrega os arquivos ao iniciar, serve consultas somente de
leitura e atende conexões concorrentes.

## Endpoints

Todas as respostas usam `application/json; charset=utf-8`, com chaves
ordenadas.

| Método | Caminho | Resposta |
|---|---|---|
| GET | `/health` | `{"status":"ok"}` |
| GET | `/receita-por-categoria` | Lista ordenada de categorias e receita como texto com duas casas |
| GET | `/receita-por-categoria/{categoria}` | Objeto de categoria; `404` se ausente |
| GET | `/top-categorias` | Conteúdo do dashboard ordenado por `rank`; rank inteiro e valores formatados |
| GET | `/resumo` | Conteúdo de `pipeline_summary.json` |

`404` indica caminho ou categoria não encontrada; `405` indica método não
permitido. Ambos usam `{"erro":"mensagem"}`. Se o diretório ou os arquivos
obrigatórios não existirem na inicialização, o processo termina com erro
explícito.

## Chamadas de exemplo

```bash
curl -i http://localhost:8000/health
curl -i http://localhost:8000/receita-por-categoria/livros
curl -i http://localhost:8000/top-categorias
curl -i http://localhost:8000/resumo
curl -i http://localhost:8000/categoria-ausente
```

Exemplos de resposta:

```json
{"status":"ok"}
```

```json
{"category":"livros","revenue":"125.40"}
```

```json
{"erro":"Caminho não encontrado: /categoria-ausente"}
```
