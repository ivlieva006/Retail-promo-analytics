WITH agg AS (
    SELECT s.store_id, s.period_id, SUM(s.sales_volume) AS sales_volume
    FROM sales s
    JOIN store_chars sc ON s.store_id = sc.store_id
    JOIN store_types st ON sc.store_type_id = st.type_id
    WHERE st.type_name = 'supermarkets' AND s.sales_volume > 0
    GROUP BY s.store_id, s.period_id
), ordered AS (
    SELECT *, CASE WHEN LAG(period_id) OVER (
        PARTITION BY store_id ORDER BY period_id
    ) = period_id - 1 THEN 0 ELSE 1 END AS start_flag
    FROM agg
), islands AS (
    SELECT *, SUM(start_flag) OVER (
        PARTITION BY store_id ORDER BY period_id ROWS UNBOUNDED PRECEDING
    ) AS promo_seq
    FROM ordered
)
SELECT store_id, promo_seq, COUNT(DISTINCT period_id) AS weeks,
       SUM(sales_volume) AS total_sales
FROM islands
GROUP BY store_id, promo_seq
ORDER BY store_id, promo_seq;
