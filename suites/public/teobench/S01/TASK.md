# Paid revenue including zero

Write a single read-only SQLite SELECT (WITH is allowed), no markdown, no explanation. Output column order and row order must match the specification. No sample-specific literals. customers(id INTEGER); orders(id INTEGER,customer_id INTEGER,amount INTEGER,status TEXT). Return [customer_id,revenue] for every customer, sorted by id. Revenue is sum(amount) for status exactly 'paid'; zero if none.
