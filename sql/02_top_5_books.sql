SELECT
    p.product_id,
    p.title AS book_title,
    p.category,
    SUM(o.quantity) AS units_sold,
    ROUND(SUM(o.quantity * o.unit_price_cents) / 100.0, 2) AS revenue_azn
FROM fact_orders o
JOIN dim_products p ON p.product_id = o.product_id
WHERE o.status = 'completed'
GROUP BY p.product_id, p.title, p.category
ORDER BY SUM(o.quantity * o.unit_price_cents) DESC, p.product_id
LIMIT 5;
