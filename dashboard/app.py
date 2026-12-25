import altair as alt
import duckdb
import pandas as pd
import streamlit as st
from pathlib import Path

st.set_page_config(page_title="Retail Stockout Diagnostics", layout="wide")

DB_PATH = Path("data/processed/retail_stockout.duckdb")
ROP_CSV = Path("data/processed/rop_recommendations.csv")

st.title("Retail Supply Chain & Stockout Diagnostics")
st.caption("Root-cause attribution, supplier OTIF reliability, and 95% service-level ROP recommendations.")

if not DB_PATH.exists() or not ROP_CSV.exists():
    import subprocess, sys
    with st.spinner("First-time setup: generating dataset and running DuckDB pipeline..."):
        subprocess.run([sys.executable, "src/generate_data.py"], check=True)
        subprocess.run([sys.executable, "src/run_pipeline.py"], check=True)
        subprocess.run([sys.executable, "src/optimize_rop.py"], check=True)

@st.cache_data
def load_data():
    con = duckdb.connect(str(DB_PATH), read_only=True)
    root_cause = con.execute("SELECT * FROM v_root_cause_summary").df()
    suppliers = con.execute("""
        SELECT
            s.supplier_name,
            COUNT(*) AS total_pos,
            ROUND(AVG(CASE WHEN p.is_otif THEN 100.0 ELSE 0.0 END), 1) AS otif_pct,
            ROUND(AVG(p.delay_days), 2) AS avg_delay_days
        FROM fact_po_clean p
        JOIN dim_suppliers s USING (supplier_id)
        GROUP BY 1
        ORDER BY otif_pct ASC
    """).df()
    con.close()
    rop = pd.read_csv(ROP_CSV)
    return root_cause, suppliers, rop

root_cause_df, suppliers_df, rop_df = load_data()

# Sidebar filters
st.sidebar.header("Filters")
abc_options = ["A", "B", "C"]
store_options = sorted(rop_df["store_id"].unique().tolist())

if "tier_filter" not in st.session_state:
    st.session_state.tier_filter = abc_options.copy()
if "store_filter" not in st.session_state:
    st.session_state.store_filter = store_options.copy()

if st.sidebar.button("Reset filters", use_container_width=True):
    st.session_state.tier_filter = abc_options.copy()
    st.session_state.store_filter = store_options.copy()
    st.rerun()

tier_filter = st.sidebar.pills(
    "ABC Tier",
    options=abc_options,
    selection_mode="multi",
    key="tier_filter",
)
store_filter = st.sidebar.pills(
    "Store",
    options=store_options,
    selection_mode="multi",
    key="store_filter",
)

filtered_rop = rop_df[
    rop_df["abc_tier"].isin(tier_filter or abc_options)
    & rop_df["store_id"].isin(store_filter or store_options)
]

# Top KPI row
col1, col2, col3, col4 = st.columns(4)
rev = filtered_rop['est_lost_revenue'].sum()
stockout_days = int(filtered_rop['stockout_days'].sum())
pair_count = len(filtered_rop)
avg_otif = float(suppliers_df['otif_pct'].mean())

col1.metric(
    "Est. Lost Revenue",
    f"${rev/1e6:.2f}M" if rev >= 1e6 else f"${rev:,.0f}",
    delta="Primary: Under-set ROP",
    delta_color="inverse",
    border=True,
    help="Estimated revenue lost during zero-inventory days across the filtered store-SKU pairs.",
)
col2.metric(
    "Total Stockout SKU-Days",
    f"{stockout_days:,}",
    delta=f"{stockout_days / max(pair_count, 1):.1f} days / pair avg",
    delta_color="off",
    border=True,
    help="Cumulative days where on-hand inventory hit zero in the current filter.",
)
col3.metric(
    "Store-SKU Pairs",
    f"{pair_count:,}",
    delta="ABC Tiered · 95% CSL",
    delta_color="off",
    border=True,
    help="Active store-SKU combinations evaluated by the ROP optimizer.",
)
col4.metric(
    "Avg. Supplier OTIF",
    f"{avg_otif:.1f}%",
    delta=f"{avg_otif - 95.0:+.1f} pts vs 95% target",
    delta_color="normal",
    border=True,
    help="On-Time In-Full delivery rate across supplier purchase orders.",
)

st.divider()

# Charts
left, right = st.columns(2)
with left:
    st.subheader("Lost Revenue by Root Cause")
    rc_chart = (
        alt.Chart(root_cause_df)
        .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
        .encode(
            x=alt.X("root_cause:N", sort="-y", title=None, axis=alt.Axis(labelAngle=-15, labelLimit=220, labelOverlap=False)),
            y=alt.Y("est_lost_revenue:Q", title="Est. Lost Revenue ($)"),
            color=alt.Color("root_cause:N", legend=None, scale=alt.Scale(scheme="tableau10")),
            tooltip=["root_cause", "stockout_sku_days", alt.Tooltip("est_lost_revenue:Q", format="$,.2f")],
        )
        .properties(height=320)
    )
    st.altair_chart(rc_chart, use_container_width=True)

with right:
    st.subheader("Supplier OTIF (%)")
    otif_chart = (
        alt.Chart(suppliers_df)
        .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
        .encode(
            x=alt.X("supplier_name:N", sort="y", title=None, axis=alt.Axis(labelAngle=-15, labelLimit=220, labelOverlap=False)),
            y=alt.Y("otif_pct:Q", title="OTIF (%)", scale=alt.Scale(domain=[0, 100])),
            color=alt.Color("otif_pct:Q", legend=None, scale=alt.Scale(domain=[40, 100], scheme="redyellowgreen")),
            tooltip=["supplier_name", "total_pos", "otif_pct", "avg_delay_days"],
        )
        .properties(height=320)
    )
    st.altair_chart(otif_chart, use_container_width=True)

st.subheader("Supplier Reliability Table")
st.dataframe(suppliers_df, use_container_width=True, hide_index=True)

st.subheader("Priority Reorder Point (ROP) Recalibration")
display_cols = [
    "store_id", "sku_id", "sku_name", "abc_tier", "supplier_name",
    "stockout_days", "est_lost_revenue", "current_rop", "safety_stock", "recommended_rop", "rop_delta"
]
st.dataframe(
    filtered_rop[display_cols].head(25),
    use_container_width=True,
    hide_index=True,
)
