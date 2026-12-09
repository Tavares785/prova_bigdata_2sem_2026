-- Organização 1 (raw), sem filtro: agrega uma única coluna da tabela toda.
-- Em JSON o Athena lê todas as colunas de todas as linhas.
SELECT ROUND(SUM(price), 2) AS valor_total FROM raw_events;
