-- Organização 1 (raw): JSON Lines, sem partição.
-- O filtro em ts não evita a leitura: o Athena precisa abrir o arquivo inteiro.
SELECT event_type, COUNT(*) AS eventos, ROUND(SUM(price), 2) AS valor
FROM raw_events
WHERE ts >= 1735689600   -- 2025-01-01 00:00:00 UTC
  AND ts <  1738368000   -- 2025-02-01 00:00:00 UTC
GROUP BY event_type
ORDER BY event_type;
