-- Organização 2 (silver), sem filtro: em Parquet colunar o Athena lê só a
-- coluna price (todas as partições), por isso escaneia bem menos.
SELECT SUM(price) AS valor_total FROM silver_events;
