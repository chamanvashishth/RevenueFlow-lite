# RevenueFlow lite

![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB) ![Streamlit explorer](https://img.shields.io/badge/Streamlit-source_explorer-B43F50) ![pytest](https://img.shields.io/badge/pytest-source_checks-096B72) [![GitHub Actions source checks](https://github.com/chamanvashishth/RevenueFlow-lite/actions/workflows/test.yml/badge.svg)](https://github.com/chamanvashishth/RevenueFlow-lite/actions/workflows/test.yml)

**A customer upgrades to a $50 plan. Their February payment fails. What happens to recurring revenue?** For customer `C001`, the contract still contributes $50 in February. Cancellation in April brings it to zero. The subscription event and the invoice answer different questions.

All data is synthetic. The first milestone lets you follow these records through two billing extracts. The warehouse design below describes how they will become monthly revenue and retention metrics.

## Inside the running pipeline

![Python generates repeatable customer histories, writes two CSV batches, and Streamlit reads the selected table on demand.](docs/source-pipeline.gif)

| When | What runs | What you can inspect |
| --- | --- | --- |
| Generate a snapshot | Python simulates a year of subscription changes and month-end invoices with seed 42. | Follow C001 from Basic to Pro, through cancellation and reactivation. |
| Deliver the extracts | The generator writes four CSVs per batch. It injects repeated keys and two invalid records. | A January invoice appears in both deliveries. Counting both would inflate billing. |
| Open the app | Streamlit reads the bundled CSV for the selected batch and table. Switching the selector reads a different file. | Open **batch_02 → invoices** to inspect or download all 139 physical rows. |
| Push code or open a pull request | GitHub Actions runs pytest against fresh synthetic data. | Check reproducibility, injected defects and the reference customer's lifecycle. |

**Planned warehouse stack:** DuckDB for incremental loading and quarantine, then dbt-duckdb for plan history, the monthly spine and revenue marts.

```mermaid
flowchart TD
  A["CSV batches"] --> B["DuckDB: validate and deduplicate"]
  B -->|Rejected| Q["Quarantine with reason"]
  B -->|Accepted events| H["dbt: plan history"]
  H --> S["Customer-month spine"]
  S --> M["MRR waterfall, retention and churn"]
  B -->|Accepted invoices| F["Failed payment amount"]
```

## Run locally

With Python 3.12 installed, clone the repository and run:

```sh
git clone https://github.com/chamanvashishth/RevenueFlow-lite.git
cd RevenueFlow-lite
python -m pip install -r requirements.txt
python generate.py --seed 42
python -m pytest -q
python -m streamlit run streamlit_app.py
```

Expected with seed 42, counting physical rows including injected errors:

| Extract | Plans | Customers | Events | Invoices |
| --- | ---: | ---: | ---: | ---: |
| batch_01 | 3 | 25 | 44 | 82 |
| batch_02 | 0 | 5 | 48 | 139 |

Expect three passing tests. They check reproducibility, injected defects and one known lifecycle. The included GitHub Actions workflow runs these checks on pushes and pull requests. Use a separate output directory for another seed.

## Source contract

Each customer can have one active subscription. Plans have immutable monthly USD prices in integer cents. The extracts cover January through June and July through December 2025. Each extract contains four CSV files with headers, even when a table has zero new rows.

| File | Grain and stable key | Meaning |
| --- | --- | --- |
| customers.csv | One account per customer_id | Signup date is the first subscription date. |
| plans.csv | One price per plan_id | Basic is $20, Pro $50 and Team $90 per month. |
| events.csv | One state change per event_id | effective_date is the first day of the new state. plan_id is the resulting plan and is empty on cancel. |
| invoices.csv | One monthly bill per invoice_id | invoice_date is month end. status is paid or failed. There are no retries, taxes, credits or prorations. |

An event or invoice ID uses the customer and service month start, independent of the file name and row position. This fits a source with at most one event and one invoice per customer per month. A failed invoice does not cancel a subscription. Customer C001 illustrates this in February. Its contracted MRR is $50 even though its $50 invoice failed.

The first batch repeats an event. The second replays a first-batch invoice. Both are exact copies. The second batch also contains an event for an unknown customer and a negative invoice. These should eventually produce quarantine reasons unknown_customer and negative_amount. Preserve the original bad row and its reason. Count each rejected source record once on rerun.

## Your first SQL exercise

In DuckDB, read both events CSVs with read_csv_auto('data/landing/batch_*/events.csv'). Write a query returning event_id and physical_row_count for IDs seen more than once. Then run the same check for invoice_id across both invoices CSVs. Expected with seed 42: one repeated key per query, with two rows for each key. Send your queries for review. Explain why checking each batch independently would miss one of these cases.

## Warehouse metric contract for later milestones

Reporting spans January through December 2025. Plan periods include valid_from and exclude valid_to. The next event ends the current period. An open final period has a null end date. Cancel starts an inactive period. The monthly spine includes every customer-month from first start through the reporting cutoff, including months spent inactive.

| Metric | Definition |
| --- | --- |
| Closing MRR | Sum of contracted monthly plan prices active at month end. An inactive customer contributes zero. |
| Opening MRR | Previous month's closing MRR. For the first month, opening is zero because the synthetic business starts in January. |
| New and reactivation MRR | A move from zero to positive is new on first activation and reactivation after an earlier active month. Count the closing balance as a positive movement. |
| Expansion and contraction MRR | For customers positive at both endpoints, use closing minus opening. An increase is expansion and a decrease is signed negative contraction. |
| Churn MRR | For a positive-to-zero customer, record the negative opening balance. |
| MRR waterfall | Sum movements at customer-month grain. Opening + new + reactivation + expansion + contraction + churn = closing. |
| Net revenue retention (NRR) | Closing MRR of customers active at opening divided by those customers' opening MRR. Customers inactive at opening do not enter either sum. |
| Logo churn rate | Number of customers active at opening and inactive at close divided by customers active at opening. A logo is one customer. |
| Cohort retention | Group customers by first active month. At each observed month age, divide active cohort customers by original cohort size. Reactivation counts as active. Omit future ages. |
| Failed payment amount | Sum positive invoice amounts with status failed by invoice month, after validation and deduplication. |

Return null for ratios with zero denominator. Store and reconcile cents before formatting currency. The remaining milestones will use DuckDB for incremental ingestion and quarantine, dbt-duckdb for plan history, spine, marts and reconciliation tests, and Streamlit to explore the results. Warehouse SQL starts with your draft.

## Deploy on Streamlit Community Cloud

Open [Streamlit Community Cloud](https://share.streamlit.io/), choose **Create app**, and use these settings.

| Field | Value |
| --- | --- |
| Repository | `chamanvashishth/RevenueFlow-lite` |
| Branch | `main` |
| Main file path | `streamlit_app.py` |
| Python version | `3.12` |

Leave secrets empty. Dependencies and both synthetic batches are committed, so startup only reads the selected CSV. After deployment, select **batch_02 → invoices** and verify that **Source rows** shows **139**.
