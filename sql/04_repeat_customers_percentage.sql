-- Denominator: all registered customers.
-- Repeat = more than one valid order, regardless of status.
WITH customer_orders AS (
    SELECT c.customer_id, COUNT(o.order_id) AS order_count
    FROM dim_customers c
    LEFT JOIN fact_orders o ON o.customer_id = c.customer_id
    GROUP BY c.customer_id
)
SELECT
    COUNT(*) FILTER (WHERE order_count > 1) AS repeat_customers,
    COUNT(*) AS all_registered_customers,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE order_count > 1) / NULLIF(COUNT(*), 0),
        2
    ) AS repeat_customer_pct
FROM customer_orders;
