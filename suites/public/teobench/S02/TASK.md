# Latest event with tie break

Write a single read-only SQLite SELECT (WITH is allowed), no markdown, no explanation. Output column order and row order must match the specification. No sample-specific literals. events(id INTEGER,entity INTEGER,stamp INTEGER,value TEXT). Return [entity,value] from each entity's latest event; greatest stamp wins, then greatest id. Order by entity.
