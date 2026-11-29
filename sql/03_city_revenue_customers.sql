-- customer_count: registered customers (including those without valid orders).
-- ordering_customers: customers with at least one valid order of any status.
SELECT
    c.city,
    COUNT(DISTINCT c.customer_id) AS customer_count,
    COUNT(DISTINCT c.customer_id) FILTER (WHERE o.order_id IS NOT NULL)
        AS ordering_customers,
    ROUND(
        COALESCE(SUM(o.quantity * o.unit_price_cents)
                 FILTER (WHERE o.status = 'completed'), 0) / 100.0,
        2
    ) AS revenue_azn
FROM dim_customers c
LEFT JOIN fact_orders o ON o.customer_id = c.customer_id
GROUP BY c.city
ORDER BY revenue_azn DESC, c.city;
