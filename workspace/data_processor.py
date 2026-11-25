"""Processes transaction records from sample_data.json."""
import json
from pathlib import Path


def load_records(filepath: str = "sample_data.json") -> list[dict]:
    data = json.loads(Path(filepath).read_text(encoding="utf-8"))
    return data.get("orders", [])


def summarize_orders(records: list[dict]) -> dict:
    total_revenue = 0.0
    by_status = {}
    for item in records:
        # BUG: Assumes 'amount' and 'status' always exist and amount is positive
        total_revenue += item["amount"]
        status = item["status"]
        by_status[status] = by_status.get(status, 0) + 1

    avg_order = total_revenue / len(records)  # BUG: crashes when records is empty
    return {
        "count": len(records),
        "total_revenue": round(total_revenue, 2),
        "average_order": round(avg_order, 2),
        "by_status": by_status,
    }


if __name__ == "__main__":
    orders = load_records()
    print(json.dumps(summarize_orders(orders), indent=2))
