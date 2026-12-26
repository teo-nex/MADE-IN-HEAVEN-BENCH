# Strictly ordered funnel

Write a single read-only SQLite SELECT (WITH is allowed), no markdown, no explanation. Output column order and row order must match the specification. No sample-specific literals. events(id INTEGER,user_id INTEGER,stamp INTEGER,kind TEXT). A user qualifies if some 'view' row precedes some 'cart' row which precedes some 'buy' row. Precedence uses lexicographic (stamp,id), so equal stamps use increasing id; unrelated events are ignored. Return [user_id] once per qualifying user, ascending.
