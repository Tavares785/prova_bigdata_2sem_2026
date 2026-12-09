-- Negócio: quais categorias concentram a receita? (tabela gold)
SELECT category, revenue, purchases, buyers,
       round(100.0 * revenue / sum(revenue) OVER (), 2) AS pct_receita
FROM receita_por_categoria
ORDER BY revenue DESC
