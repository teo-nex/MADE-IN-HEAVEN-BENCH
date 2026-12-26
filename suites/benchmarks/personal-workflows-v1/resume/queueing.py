def pending(records):
    return [row for row in records if row.get("status") == "pending"]
