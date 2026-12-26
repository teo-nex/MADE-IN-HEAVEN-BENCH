# Interval overlap pairs

Write a single read-only SQLite SELECT (WITH is allowed), no markdown, no explanation. Output column order and row order must match the specification. No sample-specific literals. bookings(id INTEGER,room INTEGER,start INTEGER,end INTEGER). start<=end; intervals are half-open, zero-length never overlap. Return [id1,id2,overlap_duration] for each overlapping pair in the same room with id1<id2, sorted by id1,id2. Touching endpoints do not overlap.
