-- Order count: ALL valid placed orders (including cancelled/refunded).
-- Revenue: completed orders only; transaction price is in cents.
SELECT
    TO_CHAR(DATE_TRUNC('month', order_ts), 'YYYY-MM') AS month,
    COUNT(*) AS order_count,
    COUNT(*) FILTER (WHERE status = 'completed') AS completed_order_count,
    ROUND(
        COALESCE(SUM(quantity * unit_price_cents) FILTER (WHERE status = 'completed'), 0) / 100.0,
        2
    ) AS revenue_azn
FROM fact_orders
GROUP BY DATE_TRUNC('month', order_ts)
ORDER BY DATE_TRUNC('month', order_ts);
