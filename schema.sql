-- Three-table star schema: customer and book dimensions + one order fact.
-- The source contains one book per order_id.
CREATE TABLE IF NOT EXISTS dim_customers (
    customer_id TEXT PRIMARY KEY,
    full_name TEXT NOT NULL,
    city TEXT NOT NULL,
    signup_date DATE NOT NULL,
    email TEXT
);

CREATE TABLE IF NOT EXISTS dim_products (
    product_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    list_price_cents INTEGER CHECK (list_price_cents >= 0)
);

CREATE TABLE IF NOT EXISTS fact_orders (
    order_id TEXT PRIMARY KEY,
    order_ts TIMESTAMP NOT NULL,
    customer_id TEXT NOT NULL REFERENCES dim_customers(customer_id),
    product_id TEXT NOT NULL REFERENCES dim_products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_cents INTEGER NOT NULL CHECK (unit_price_cents >= 0),
    status TEXT NOT NULL CHECK (status IN ('completed', 'cancelled', 'refunded')),
    source_priority INTEGER NOT NULL CHECK (source_priority IN (0, 1))
);
