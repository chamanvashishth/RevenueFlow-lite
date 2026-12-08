import csv
from collections import Counter

from generate import generate


def read(folder, table):
    result = []
    for path in sorted(folder.glob(f"batch_*/{table}.csv")):
        with path.open(newline="") as handle:
            result.extend(csv.DictReader(handle))
    return result


def snapshot(folder):
    return {p.relative_to(folder): p.read_bytes() for p in folder.glob("batch_*/*.csv")}


def test_reproducibility(tmp_path):
    generate(tmp_path)
    original = snapshot(tmp_path)
    assert len(original) == 8
    generate(tmp_path)
    assert original == snapshot(tmp_path)
    generate(tmp_path, seed=7)
    assert original != snapshot(tmp_path)


def test_dirty_inputs(tmp_path):
    generate(tmp_path)
    customers = {r["customer_id"] for r in read(tmp_path, "customers")}
    assert len(customers) == 30
    for table, key in [("events", "event_id"), ("invoices", "invoice_id")]:
        rows = read(tmp_path, table)
        counts = Counter(row[key] for row in rows)
        repeated = [r for r in rows if counts[r[key]] > 1]
        assert len(repeated) == 2 and repeated[0] == repeated[1]
    assert [r["event_id"] for r in read(tmp_path, "events")
            if r["customer_id"] not in customers] == ["E-invalid"]
    assert [r["invoice_id"] for r in read(tmp_path, "invoices")
            if int(r["amount_cents"]) < 0] == ["I-invalid"]


def test_reference_lifecycle(tmp_path):
    generate(tmp_path)
    events = {r["effective_date"]: (r["event_type"], r["plan_id"])
              for r in read(tmp_path, "events") if r["customer_id"] == "C001"}
    assert events == {
        "2025-01-01": ("start", "basic"), "2025-02-01": ("upgrade", "pro"),
        "2025-03-01": ("downgrade", "basic"), "2025-04-01": ("cancel", ""),
        "2025-07-01": ("reactivate", "pro"),
    }
    invoices = {r["invoice_date"]: r for r in read(tmp_path, "invoices")
                if r["customer_id"] == "C001" and int(r["amount_cents"]) >= 0}
    assert invoices["2025-02-28"]["status"] == "failed"
    assert int(invoices["2025-02-28"]["amount_cents"]) == 5000
    assert len(invoices) == 9
