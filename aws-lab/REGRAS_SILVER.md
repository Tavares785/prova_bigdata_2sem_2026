# Regras da camada silver

Implementadas em `aws-lab/job/etl_job.py` (lista `REGRAS` e função `separar`) e testadas em `tests/test_etl_job.py`, com dados sintéticos separados da amostra oficial. Cada regra abaixo tem pelo menos um registro de teste que a viola.

## Como um registro é avaliado

1. `events.jsonl` é lido como **texto**, uma linha por registro. Linhas vazias são ignoradas (não são registros). Ler como texto guarda a linha original (`raw_line`) para a quarentena e separa "JSON quebrado" de "campo com tipo errado".
2. Cada campo é convertido com tolerância a erro: inteiros aceitam `1036` e `"1036"` e recusam `1.5`, `"abc"` e `true`; `price` aceita número ou texto numérico.
3. As regras são aplicadas **na ordem da tabela**. O registro recebe **um único motivo**: o da primeira regra violada. Assim as contagens da quarentena somam o total de rejeitados, sem dupla contagem. Um registro com `user_id` nulo e preço negativo conta como `user_id_invalido`.
4. Entre os registros válidos, a deduplicação por `event_id` é a última regra.

## Regras

| Ordem | Motivo (`motivo`) | Rejeita quando | Por quê |
|---|---|---|---|
| 1 | `json_invalido` | a linha não é um objeto JSON válido | nada do registro é confiável |
| 2 | `event_id_nulo` | `event_id` ausente, nulo ou só espaços | sem chave não há deduplicação nem rastreio |
| 3 | `user_id_invalido` | `user_id` ausente, nulo ou não inteiro | a receita por usuário e o funil dependem dele |
| 4 | `product_id_invalido` | `product_id` ausente, nulo ou não inteiro | o join com o catálogo dependeria de um valor inválido |
| 5 | `event_type_fora_do_dominio` | `event_type` diferente de `view`, `add_to_cart`, `purchase` (comparação exata, com caixa) | o domínio é fechado no README; `VIEW` ou `refund` não são aceitos |
| 6 | `price_invalido` | `price` ausente, não numérico, `NaN`, `<= 0` ou `> 1.000.000` | preço zero ou negativo distorce a receita; o teto barra valores absurdos |
| 7 | `ts_invalido` | `ts` ausente, nulo, não inteiro ou `<= 0` | a partição `dt` e a receita diária dependem dele |
| 8 | `duplicata_event_id` | outro registro válido tem o mesmo `event_id` | fica a **primeira ocorrência por `ts`** (desempate pela linha original); as demais vão para a quarentena |

## Saídas

* `silver/events/mes=AAAA-MM/*.parquet`: `event_id` (string), `user_id` e `product_id` (bigint), `event_type` (string), `price` (`decimal(18,2)`), `ts` (bigint, epoch em segundos), `dt` (data UTC de `ts`) e a partição `mes`. A partição é mensal porque, na escala padrão, os 5 milhões de eventos cobrem ~3 472 dias, com ~25 KB de Parquet por dia; partições diárias gerariam milhares de arquivos pequenos.
* `quarentena/*.json`: uma linha por registro rejeitado, com `motivo` e `raw_line` (a linha original, sem alteração).

## O que estas regras não cobrem

* **`product_id` sem produto no catálogo** não é rejeitado na silver. Esses eventos ficam na silver e somem da `receita_por_categoria` pelo `INNER JOIN`, exatamente como no estágio `sql`, para que as duas receitas continuem comparáveis.
* `products.parquet` não passa por regras; o gerador produz o catálogo limpo.
* Os dados do gerador são limpos: a execução local sobre o volume pequeno teve **0 rejeitados** (ver `docs/evidencias/local/job-local.txt`). As regras são provadas pelos dados sintéticos dos testes.
