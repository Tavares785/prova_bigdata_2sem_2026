-- Comparação: receita e nº de compras (organização A: JSON sem partição)
SELECT count(*) AS compras, sum(price) AS receita
FROM raw_events
WHERE event_type = 'purchase'
