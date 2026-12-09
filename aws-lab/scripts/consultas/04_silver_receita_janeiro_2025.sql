-- Organização 2 (silver): Parquet particionado por ano/mes.
-- O filtro nas partições faz o Athena ler só a pasta ano=2025/mes=1.
SELECT event_type, COUNT(*) AS eventos, SUM(price) AS valor
FROM silver_events
WHERE ano = 2025 AND mes = 1
GROUP BY event_type
ORDER BY event_type;
