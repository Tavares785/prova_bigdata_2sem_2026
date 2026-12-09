# Modelo dimensional da MercadoFacil

## Grão e processo de negócio

O processo principal é a interação de um usuário com um produto. O grão de
`fato_evento` é **uma linha por `event_id`**, seja visualização, adição ao
carrinho ou compra. Esse grão mantém o funil observável sem somar eventos
diferentes como se fossem vendas.

## Dimensões e fatos

- `dim_produto`: uma versão de produto por chave substituta, com o
  `product_id` de origem único; categoria e marca descrevem o produto.
- `dim_usuario`: uma linha por `user_id` de origem. O identificador de origem
  deve ser protegido em produção.
- `dim_tempo`: uma linha por data, com ano, mês, dia e atributos de calendário.
- `fato_evento`: medida aditiva `event_count` (sempre 1), `revenue` (preço
  apenas para `purchase`, zero nos demais eventos) e indicador de conversão.
- `fato_review`: uma linha por `review_id`, com rating e quantidade de tokens;
  relaciona-se ao produto, sem inferir usuário que não existe na origem.

Chaves substitutas inteiras desacoplam o warehouse dos identificadores de
origem. As chaves naturais são mantidas para rastreabilidade e deduplicação.
`revenue` usa `DECIMAL(12,2)` para não introduzir erros de ponto flutuante em
medidas monetárias.

## Pergunta analítica

> Qual foi a receita de compras e o número de compras por categoria e mês?

O DDL e a consulta de referência estão em `modelo-dimensional.sql`.
