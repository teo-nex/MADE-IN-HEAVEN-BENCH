# Payments minus refunds

Write a single read-only SQLite SELECT (WITH is allowed), no markdown, no explanation. Output column order and row order must match the specification. No sample-specific literals. customers(id INTEGER); orders(id INTEGER,customer_id INTEGER); payments(id INTEGER,order_id INTEGER,amount INTEGER); refunds(id INTEGER,payment_id INTEGER,amount INTEGER). Return [customer_id,net] for all customers sorted by id. Net is sum of their payments minus sum of all refunds attached to those payments, each row counted once. Include zero. Negative net is allowed.
