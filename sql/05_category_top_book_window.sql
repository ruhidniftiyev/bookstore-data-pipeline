WITH book_revenue AS (
    SELECT
        p.category, p.product_id, p.title AS book_title,
        SUM(o.quantity * o.unit_price_cents) AS revenue_cents
    FROM fact_orders o
    JOIN dim_products p ON p.product_id = o.product_id
    WHERE o.status = 'completed'
    GROUP BY p.category, p.product_id, p.title
), ranked AS (
    SELECT
        category, product_id, book_title, revenue_cents,
        ROW_NUMBER() OVER (
            PARTITION BY category
            ORDER BY revenue_cents DESC, product_id
        ) AS place
    FROM book_revenue
)
SELECT
    category, product_id, book_title,
    ROUND(revenue_cents / 100.0, 2) AS revenue_azn
FROM ranked
WHERE place = 1
ORDER BY category;
