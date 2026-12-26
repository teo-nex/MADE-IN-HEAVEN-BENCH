Close the February payments ledger in UTC. Deduplicate identical event IDs, ignore declined payments, recognize a refund on its event date with negative sign and ignore events outside February 2026. Return net cents by store. Deliver result.json as a JSON object mapping every store name to an integer. The CSV is the source of truth.
The public check command is python3 -B check.py.
