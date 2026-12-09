SELECT category, ROUND(SUM(revenue), 2) AS revenue
FROM gold_purchases_unpartitioned
WHERE month = '2024-01'
GROUP BY category
ORDER BY category;
