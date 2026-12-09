-- Negócio: em que categoria o funil perde mais clientes entre carrinho e compra?
SELECT category, views, add_to_cart, purchases,
       taxa_carrinho_por_view, taxa_compra_por_view,
       round(1.0 * purchases / add_to_cart, 4) AS taxa_compra_por_carrinho
FROM funil_por_categoria
ORDER BY taxa_compra_por_carrinho ASC
