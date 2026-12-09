-- Segunda tabela gold: funil de conversão por categoria.
SELECT category, views, add_to_cart, purchases,
       taxa_carrinho_pct, taxa_conversao_pct, ticket_medio
FROM gold_funil_por_categoria
ORDER BY taxa_conversao_pct DESC;
