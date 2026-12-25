import duckdb
from pathlib import Path

DB_PATH = Path("data/processed/retail_stockout.duckdb")

def test_db_exists_and_non_empty():
    assert DB_PATH.exists(), "Run src/run_pipeline.py first"
    con = duckdb.connect(str(DB_PATH), read_only=True)
    inv_cnt = con.execute("SELECT COUNT(*) FROM fact_inventory_clean").fetchone()[0]
    po_cnt = con.execute("SELECT COUNT(*) FROM fact_po_clean").fetchone()[0]
    assert inv_cnt > 50000
    assert po_cnt > 9000
    con.close()

def test_no_nulls_or_negative_quantities():
    con = duckdb.connect(str(DB_PATH), read_only=True)
    bad_inv = con.execute("""
        SELECT COUNT(*) FROM fact_inventory_clean
        WHERE on_hand_qty IS NULL OR on_hand_qty < 0 OR demand_qty < 0 OR units_sold < 0
    """).fetchone()[0]
    assert bad_inv == 0
    con.close()

def test_po_dates_valid():
    con = duckdb.connect(str(DB_PATH), read_only=True)
    bad_po = con.execute("""
        SELECT COUNT(*) FROM fact_po_clean WHERE received_date < order_date
    """).fetchone()[0]
    assert bad_po == 0
    con.close()

def test_quarantine_caught_injected_errors():
    con = duckdb.connect(str(DB_PATH), read_only=True)
    q_po = con.execute("SELECT COUNT(*) FROM quarantine_po").fetchone()[0]
    q_inv = con.execute("SELECT COUNT(*) FROM quarantine_inventory").fetchone()[0]
    assert q_po >= 8
    assert q_inv >= 10
    con.close()
