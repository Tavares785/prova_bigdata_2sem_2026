# Regras da camada silver

A silver recebe os arquivos da raw **como texto** (todos os campos lidos como
`string`) e decide, registro a registro, se ele é aceito ou vai para a
quarentena. Ler como texto é proposital: se o Spark tipasse na leitura, um
`"abc"` em `price` viraria `null` sem aviso, e não daria para separar
"veio nulo" de "veio com tipo errado".

Implementação: `aws-lab/job/etl_mercadofacil.py` (funções `classificar_*`).
Prova de que cada regra funciona: `aws-lab/job/fixtures/sujos/` (um caso
sujo por regra) e `aws-lab/tests/test_etl.py`.

## Como as regras são aplicadas

1. As regras de linha são avaliadas **em ordem de prioridade**. O registro
   recebe **um único motivo**, o da primeira regra violada. Assim cada
   rejeitado é contado uma vez e o relatório soma exatamente o total lido.
2. Depois, os registros ainda aceitos passam pela checagem de integridade
   referencial (`produto_inexistente`).
3. Por último, a deduplicação: entre os aceitos, fica a **primeira
   ocorrência** da chave na ordem de leitura; as demais vão para a quarentena.
   Um registro já rejeitado não "ocupa" a chave: se a 1ª cópia é inválida e a
   2ª é válida, a 2ª é mantida.
4. Produtos são processados antes de eventos e reviews, porque estes
   checam o `product_id` contra a silver de produtos.

## Quarentena

`quarentena/<base>/` (Parquet) guarda os campos **com o valor original em
texto**, mais:

| Coluna | Conteúdo |
|---|---|
| `registro_original` | a linha crua, preenchida quando o JSON é malformado |
| `motivo` | o código da regra violada (tabelas abaixo) |
| `dt_processamento` | data e hora UTC da execução do job |

`relatorios/qualidade/` (CSV) tem a contagem por base e motivo de cada
execução, incluindo `aceito`.

## Eventos (`events.jsonl`)

| Prioridade | Motivo | Regra | Justificativa | Ação | Exemplo (fixture) |
|---|---|---|---|---|---|
| 1 | `json_malformado` | a linha não é JSON válido | não há como extrair campos confiáveis | quarentena com a linha crua em `registro_original` | `{"event_id": "evt-9", ... "event_type": "view"` (sem fechar) |
| 2 | `campo_obrigatorio_nulo` | algum de `event_id, user_id, product_id, event_type, price, ts` nulo, ausente ou vazio | todos entram em alguma métrica: sem `event_id` não há deduplicação, sem `price` não há receita, sem `ts` não há partição | quarentena | `"event_id": null`; `evt-11` sem a chave `price` |
| 3 | `tipo_invalido` | `user_id`, `product_id` ou `ts` não são inteiros; `price` não converte para número | IDs são chaves de junção e `ts` vira data; um `12.5` em ID ou `"abc"` em usuário indica produtor fora do contrato | quarentena | `evt-12` com `"user_id": "abc"` |
| 4 | `event_type_invalido` | `event_type` fora de `{view, add_to_cart, purchase}` (comparação exata) | só `purchase` entra na receita; tipo desconhecido distorce o funil. Não normalizamos maiúsculas: `"PURCHASE"` é sinal de outro produtor e precisa ser investigado, não adivinhado | quarentena | `evt-13` `"refund"`; `evt-14` `"PURCHASE"` |
| 5 | `preco_invalido` | `price` <= 0, `NaN`, infinito ou > 100.000 | preço zero/negativo zera ou reduz receita; o catálogo vai de 10 a 500 com variação de ±10% no evento, então 100.000 já é 200 vezes o máximo e indica erro de unidade; o valor também precisa caber em `DECIMAL(12,2)` | quarentena | `evt-15` `0`; `evt-16` `-5.0`; `evt-20` `1e9`; `evt-23` `"NaN"` |
| 6 | `ts_invalido` | `ts` < 0 | epoch negativo é anterior a 1970, impossível para o marketplace, e geraria partição sem sentido | quarentena | `evt-19` `"ts": -100` |
| 7 | `produto_inexistente` | `product_id` não está na silver de produtos | a receita por categoria depende do join com produtos; o estágio `sql` (inner join) descartaria esses eventos em silêncio, aqui eles ficam visíveis | quarentena | `evt-17` produto `9999`; `evt-18` produto `2004` (rejeitado no catálogo) |
| 8 | `event_id_duplicado` | mesmo `event_id` de um evento já aceito | reenvio do produtor duplicaria a receita | mantém a 1ª ocorrência, demais na quarentena | 2ª linha de `evt-1`; `evt-3` repetido com preço 999 (fica o de 45.25) |

**Tipagem aplicada aos aceitos:** `user_id`, `product_id`, `ts` → `bigint`;
`price` → `DECIMAL(12,2)` (dinheiro sem erro de ponto flutuante);
`event_ts` = `timestamp_seconds(ts)` em UTC; partições `ano` e `mes`
derivadas de `event_ts`.

## Produtos (`products.json`)

| Prioridade | Motivo | Regra | Justificativa | Ação | Exemplo |
|---|---|---|---|---|---|
| 1 | `json_malformado` | o arquivo (array JSON) não é JSON válido | no formato array um erro invalida o arquivo todo; o job não quebra, manda tudo para a quarentena e a gold sai vazia, o que é visível no relatório | quarentena | (não há fixture: estragaria todos os outros casos) |
| 2 | `campo_obrigatorio_nulo` | `product_id`, `category` ou `price` nulo/vazio | sem categoria não há receita por categoria; `brand` e `title` são descritivos e podem faltar | quarentena | produto `2004` com `"category": null` |
| 3 | `tipo_invalido` | `product_id` não inteiro ou `price` não numérico | chave de junção e preço de catálogo | quarentena | `"product_id": "abc"`; `"price": "trinta"` |
| 4 | `preco_invalido` | `price` <= 0, `NaN`, infinito ou > 100.000 | mesmo critério dos eventos | quarentena | produto `2005` com `-10.0` |
| 5 | `product_id_duplicado` | mesmo `product_id` já aceito | duplicata no catálogo multiplicaria eventos no join e inflaria a receita | mantém a 1ª ocorrência | 2ª linha do `2001` (preço 999) |

## Reviews (`reviews.jsonl`)

| Prioridade | Motivo | Regra | Justificativa | Ação | Exemplo |
|---|---|---|---|---|---|
| 1 | `json_malformado` | linha não é JSON válido | idem eventos | quarentena com linha crua | `rev-8` cortado |
| 2 | `campo_obrigatorio_nulo` | `review_id`, `product_id` ou `rating` nulo/vazio | `text` pode faltar (avaliação só com nota é válida) | quarentena | `rev-9` com `"rating": null` |
| 3 | `tipo_invalido` | `product_id` não inteiro ou `rating` não numérico | | quarentena | `rev-5` `"cinco"` |
| 4 | `rating_fora_da_faixa` | `rating` não inteiro ou fora de 1 a 5 | a escala da loja é de 1 a 5 estrelas inteiras | quarentena | `rev-3` `7`; `rev-4` `4.5` |
| 5 | `produto_inexistente` | `product_id` fora da silver de produtos | review órfã não pode ser associada a categoria | quarentena | `rev-6` produto `9999` |
| 6 | `review_id_duplicado` | mesmo `review_id` já aceito | | mantém a 1ª ocorrência | 2ª linha de `rev-1` |

## Resultado esperado

Sobre `fixtures/sujos/`:

| Base | aceitos | rejeitados (por motivo) |
|---|---|---|
| events | 9 | json_malformado 1, campo_obrigatorio_nulo 2, tipo_invalido 1, event_type_invalido 2, preco_invalido 5, ts_invalido 1, produto_inexistente 2, event_id_duplicado 2 |
| products | 4 | campo_obrigatorio_nulo 1, tipo_invalido 2, preco_invalido 1, product_id_duplicado 1 |
| reviews | 3 | json_malformado 1, campo_obrigatorio_nulo 1, tipo_invalido 1, rating_fora_da_faixa 2, produto_inexistente 1, review_id_duplicado 1 |

Sobre os dados do `gerar_dados.py` (amostra e escala), **nenhum** registro
vai para a quarentena: o gerador produz dados limpos. Isso também é testado.

## O que fica de fora (limitações conhecidas)

- Não há checagem de coerência entre o preço do evento e o do catálogo
  (o gerador varia ±10%); uma regra de "desvio > X%" exigiria definir X com
  o negócio.
- Não há limite superior para `ts` (eventos "no futuro"): o gerador cria
  `ts` sequenciais que passam de 2026 no volume padrão, então a regra
  rejeitaria dados legítimos do cenário.
- `features.parquet` não passa pela silver: é um derivado para ML, gerado a
  partir de eventos já válidos, e fica só na raw.
