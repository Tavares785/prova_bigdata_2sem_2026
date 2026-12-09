# Regras de validação da camada silver

Os schemas de entrada são definidos explicitamente em `job/etl.py`. As
conversões de tipo são feitas antes das regras de domínio. Um campo incompatível
com o tipo esperado passa a nulo e é rejeitado, nunca substituído por valor
default.

| Conjunto | Regra | Motivo de rejeição |
|---|---|---|
| Eventos | `event_id`, `user_id`, `product_id`, `event_type`, `price` e `ts` não nulos e compatíveis com o tipo definido | `nulo:<campo>` |
| Eventos | Uma chave `event_id` repetida invalida todas as ocorrências, evitando escolher arbitrariamente uma linha | `duplicado:event_id` |
| Eventos | `event_type` deve ser `view`, `add_to_cart` ou `purchase` | `event_type_fora_do_dominio` |
| Eventos | `price` deve ser numérico, finito e maior que zero | `preco_invalido` |
| Produtos | Campos obrigatórios não nulos; `product_id` numérico e único | `nulo:<campo>` ou `duplicado:product_id` |
| Produtos | `price` numérico, finito e maior que zero | `preco_invalido` |
| Reviews | Campos obrigatórios não nulos; `review_id` único | `nulo:<campo>` ou `duplicado:review_id` |
| Reviews | `rating` inteiro entre 1 e 5 | `rating_fora_do_dominio` |
| Features | Campos tipados e não nulos; `event_id` único | `nulo:<campo>` ou `duplicado:event_id` |
| Features | `price` finito e positivo; `price_ratio` não negativo; `event_type_idx` em 0–2; `user_bucket` em 0–9; `converteu` em 0–1 | motivos específicos em `job/etl.py` |

Registros aceitos são gravados como Parquet em `silver/<conjunto>/`. Cada
registro rejeitado é serializado em `quarentena/registros/` com `dataset`,
`motivo` (um ou mais motivos separados por ponto e vírgula) e `registro`
original já tipado. O processo não descarta silenciosamente dados inválidos.

O job considera duplicadas todas as linhas de uma chave repetida e as envia à
quarentena; assim, não há seleção implícita de um “vencedor”. Uma correção de
origem deve remover ou corrigir a chave conflitante antes do reprocessamento.
