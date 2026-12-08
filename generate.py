"""Generate two consecutive synthetic SaaS extracts."""
import argparse
import calendar
import csv
from pathlib import Path
from random import Random

FIELDS = {
    "plans": ("plan_id", "monthly_cents"),
    "customers": ("customer_id", "signup_date"),
    "events": ("event_id", "customer_id", "effective_date", "event_type", "plan_id"),
    "invoices": ("invoice_id", "customer_id", "invoice_date", "amount_cents", "status"),
}
PRICES = {"basic": 2000, "pro": 5000, "team": 9000}


def generate(out, seed=42):
    rng = Random(seed)
    batches = [{table: [] for table in FIELDS} for _ in range(2)]
    first, second = batches
    first["plans"].extend(PRICES.items())
    for n in range(1, 31):
        customer = f"C{n:03}"
        # C001 is a fixed lifecycle used for hand-checking downstream models.
        start = 1 if n == 1 else rng.randint(1, 7)
        signup = f"2025-{start:02}-01"
        batches[int(start > 6)]["customers"].append((customer, signup))
        plan = None
        for month in range(start, 13):
            batch = batches[int(month > 6)]
            date = f"2025-{month:02}-01"
            if n == 1:
                target = {1: "basic", 2: "pro", 3: "basic", 4: None, 7: "pro"}.get(month, plan)
            elif month == start:
                target = rng.choice(list(PRICES))
            elif rng.random() < 0.30:
                target = rng.choice([None, *PRICES])
            else:
                target = plan

            if target != plan:
                if month == start:
                    kind = "start"
                elif target is None:
                    kind = "cancel"
                elif plan is None:
                    kind = "reactivate"
                else:
                    kind = "upgrade" if PRICES[target] > PRICES[plan] else "downgrade"
                batch["events"].append((f"E-{customer}-{date}", customer, date, kind, target))
            plan = target
            if plan:
                month_end = calendar.monthrange(2025, month)[1]
                status = "failed" if (n == 1 and month == 2) or rng.random() < 0.12 else "paid"
                batch["invoices"].append((f"I-{customer}-{date}", customer,
                                          f"2025-{month:02}-{month_end}", PRICES[plan], status))

    first["events"].append(first["events"][0])
    second["invoices"].append(first["invoices"][0])
    second["events"].append(("E-invalid", "C999", "2025-07-01", "start", "basic"))
    second["invoices"].append(("I-invalid", "C001", "2025-07-31", -500, "paid"))
    for number, tables in enumerate(batches, start=1):
        folder = out / f"batch_{number:02}"
        folder.mkdir(parents=True, exist_ok=True)
        for table, rows in tables.items():
            with (folder / f"{table}.csv").open("w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(FIELDS[table])
                writer.writerows(rows)
    return batches


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", type=Path, default=Path("data/landing"))
    args = parser.parse_args()
    for i, tables in enumerate(generate(args.out, args.seed), start=1):
        counts = ", ".join(f"{name}={len(rows)}" for name, rows in tables.items())
        print(f"batch_{i:02}  {counts}")
