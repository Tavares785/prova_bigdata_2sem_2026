-- Controle: Parquet sem usar a partição (isola o efeito do formato colunar)
SELECT count(*) AS eventos, sum(price) AS valor_total
FROM silver_events
