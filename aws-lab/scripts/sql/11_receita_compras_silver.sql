-- Comparação: mesma consulta (organização B: Parquet particionado por event_type)
SELECT count(*) AS compras, sum(price) AS receita
FROM silver_events
WHERE event_type = 'purchase'
