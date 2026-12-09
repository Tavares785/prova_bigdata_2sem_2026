# Modelo dimensional da MercadoFacil

## Objetivo e pergunta de negócio

O modelo permite analisar a atividade dos usuários e a receita da MercadoFacil
por produto, categoria, usuário, período e tipo de evento.

**Pergunta analítica:** qual foi a receita de compras por categoria e por mês?

## Esquema proposto

O modelo é uma estrela centrada na tabela fato `fato_evento`, relacionada às
dimensões `dim_produto`, `dim_usuario`, `dim_data` e `dim_tipo_evento`.

### Grão

Cada linha de `fato_evento` representa exatamente um evento de origem, como
uma visualização, adição ao carrinho ou compra. O identificador `event_id`
preserva a identificação do evento original e impede sua duplicação no
carregamento.

### Dimensões e fato

- `dim_produto`: uma linha por produto; `produto_key` é a chave substituta e `product_id`, a chave original. Guarda categoria, marca e título.
- `dim_usuario`: uma linha por usuário; `usuario_key` é a chave substituta e `user_id`, a chave original.
- `dim_data`: uma linha por data; `data_key` no formato AAAAMMDD permite agrupar por dia, mês, trimestre e ano.
- `dim_tipo_evento`: uma linha por tipo, como `view`, `add_to_cart` e `purchase`.
- `fato_evento`: uma linha por evento, ligada às quatro dimensões. `event_id` identifica o evento original. `valor` guarda o preço; `quantidade_eventos` vale 1 por linha. A receita soma `valor` apenas para compras.

As chaves substitutas desacoplam a tabela fato dos identificadores da origem. `product_id` e `user_id` são preservados para rastreabilidade. No carregamento, `ts` é convertido em instante e sua data associada à `dim_data`.

## Consulta analítica

Pergunta: qual foi a receita de compras por categoria e por mês?

    SELECT d.ano, d.mes, p.categoria, SUM(f.valor) AS receita
    FROM fato_evento f
    JOIN dim_data d ON d.data_key = f.data_key
    JOIN dim_produto p ON p.produto_key = f.produto_key
    JOIN dim_tipo_evento t ON t.tipo_evento_key = f.tipo_evento_key
    WHERE t.nome_evento = 'purchase'
    GROUP BY d.ano, d.mes, p.categoria
    ORDER BY d.ano, d.mes, receita DESC, p.categoria;
