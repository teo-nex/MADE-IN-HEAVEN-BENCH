# Longest consecutive-day streak

Write a single read-only SQLite SELECT (WITH is allowed), no markdown, no explanation. Output column order and row order must match the specification. No sample-specific literals. visits(user_id INTEGER,day INTEGER). Duplicate rows for a day count once. Return [user_id,longest_streak_length] for each present user ordered by user_id. Consecutive days differ by exactly 1, including negative/zero days.
