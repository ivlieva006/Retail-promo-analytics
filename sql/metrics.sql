WITH periods AS (
    {periods_query}
), per_store AS (
    SELECT store_id, COUNT(*) AS promo_count FROM periods GROUP BY store_id
)
SELECT (SELECT COUNT(*) FROM periods) AS total_promo_periods,
       (SELECT PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY weeks) FROM periods) AS median_duration,
       (SELECT PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY promo_count) FROM per_store) AS median_promo_per_store;
