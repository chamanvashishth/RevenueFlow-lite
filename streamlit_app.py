import csv
from pathlib import Path

import streamlit as st

st.set_page_config(page_title="RevenueFlow lite", layout="wide")
st.title("RevenueFlow lite")
st.caption("Milestone 1 · Synthetic SaaS billing data · 2025")
root = Path(__file__).resolve().parent / "data" / "landing"
batch = st.selectbox("Source batch", sorted(p.name for p in root.glob("batch_*")))
table = st.radio("Table", ["events", "invoices", "customers", "plans"], horizontal=True)
source = root / batch / f"{table}.csv"
with source.open(newline="", encoding="utf-8") as handle:
    rows = list(csv.DictReader(handle))
st.metric("Source rows", len(rows))
if rows:
    st.dataframe(rows, hide_index=True, width="stretch")
else:
    st.info("This extract contains no new rows for this table.")
st.download_button("Download source CSV", source.read_bytes(), source.name, "text/csv")
