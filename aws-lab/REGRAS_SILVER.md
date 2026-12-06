# Regras da camada silver

A silver contém apenas registros **tipados e válidos**. Todo registro da raw termina
em exatamente um destes lugares: `silver/<tabela>/` ou `quarentena/tabela=<tabela>/`.
Nada é descartado em silêncio.

## Como as regras são aplicadas

1. A raw é lida com **todos os campos como texto** (`StringType`) e modo
   `PERMISSIVE`. Ler já com o tipo final faria o Spark trocar um valor inválido
   (ex.: `"user_id": "abc"`) por `null` sem avisar, e não daria para separar
   "veio nulo" de "veio com tipo errado".
2. Strings vazias ou só com espaços viram `null`.
3. Cada campo é convertido para o tipo final (`cast`). Se o valor original não era
   nulo e o `cast` deu nulo, o tipo era inválido.
4. **Todas** as regras são avaliadas. A coluna `motivo` junta todas as violações
   com `;`, assim um registro com dois problemas mostra os dois.
5. A deduplicação roda só entre os registros que passaram nas demais regras: uma
   cópia inválida não "rouba" o lugar da válida.
6. Registros com `motivo` vão para a quarentena com o `registro_original` (texto
   como chegou), o `motivo` e a `data_ingestao`. Ela é particionada por `tabela`.

## events

| # | Regra | Motivo gravado | Justificativa |
|---|---|---|---|
| E1 | Linha não é um JSON válido | `json_invalido` | Linha truncada/corrompida na ingestão não pode ser interpretada |
| E2 | Campo obrigatório nulo ou vazio (`event_id`, `user_id`, `product_id`, `event_type`, `price`, `ts`) | `nulo:<campo>` | Sem qualquer um deles o evento não entra em nenhuma métrica com segurança |
| E3 | `user_id`, `product_id` ou `ts` não inteiro | `tipo_invalido:<campo>` | Chaves e tempo precisam ser inteiros para join e partição |
| E4 | `price` não numérico | `tipo_invalido:price` | Valor monetário é convertido para `DECIMAL(12,2)` (exato, sem erro de ponto flutuante) |
| E5 | `event_type` fora de `{view, add_to_cart, purchase}` (após `trim` e minúsculas) | `event_type_fora_do_dominio` | O funil só tem esses 3 passos; outro valor indica bug no produtor |
| E6 | `price <= 0` ou `price > 100000` | `preco_invalido` | Preço zero/negativo não é venda; acima de R$ 100 mil é ordem de grandeza fora do catálogo (preços do catálogo ficam entre R$ 10 e R$ 500) |
| E7 | `ts <= 0` | `ts_invalido` | Epoch não positivo é data inválida |
| E8 | `product_id` não existe na silver de produtos | `produto_inexistente` | Integridade referencial: sem produto não há categoria e a receita por categoria ficaria incompleta sem aviso |
| E9 | `event_id` repetido | `duplicado:event_id` | Reenvio do produtor duplicaria receita. Fica o primeiro por `ts` (desempate pela ordem de chegada no arquivo) |

Colunas da silver: `event_id string, user_id bigint, product_id bigint,
event_type string, price decimal(12,2), ts bigint, event_ts timestamp, event_date date`.
Particionada por `event_type` (3 valores): consultas de receita leem só
`event_type=purchase` (~10% dos dados).

## products

| # | Regra | Motivo gravado |
|---|---|---|
| P1 | JSON inválido | `json_invalido` |
| P2 | `product_id`, `category` ou `price` nulos | `nulo:<campo>` |
| P3 | `product_id` não inteiro / `price` não numérico | `tipo_invalido:<campo>` |
| P4 | `price <= 0` ou `> 100000` | `preco_invalido` |
| P5 | `product_id` repetido (fica o primeiro na ordem de chegada) | `duplicado:product_id_t` |

`category` é normalizada (`trim` + minúsculas) para que "Casa" e "casa" não virem
duas categorias na gold.

## reviews

| # | Regra | Motivo gravado |
|---|---|---|
| R1 | JSON inválido | `json_invalido` |
| R2 | Campo nulo (`review_id`, `product_id`, `rating`, `text`) | `nulo:<campo>` |
| R3 | `product_id` ou `rating` não inteiros | `tipo_invalido:<campo>` |
| R4 | `rating` fora de 1 a 5 | `rating_fora_da_faixa` |
| R5 | `review_id` repetido | `duplicado:review_id` |

## Como verificar

Os dados do gerador são limpos, por isso a quarentena sai vazia em escala. Para
exercitar cada regra, `aws-lab/scripts/injetar_sujeira.py` acrescenta um registro
inválido por regra a uma cópia dos dados, e `aws-lab/scripts/run_local.sh` roda o
job sobre ela. O teste `tests/test_etl_job.py` confere que cada motivo esperado
aparece na quarentena e que a gold bate com o estágio `sql`.
