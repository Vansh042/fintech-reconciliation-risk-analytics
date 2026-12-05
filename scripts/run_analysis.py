import csv
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "fintech_analytics.db"
SQL_DIR = BASE_DIR / "sql"
OUT_DIR = BASE_DIR / "data" / "processed"
OUT_DIR.mkdir(parents=True, exist_ok=True)

SQL_FILES = [
    "01_data_quality_audit.sql",
    "02_payment_reconciliation.sql",
    "03_delinquency_par_analysis.sql",
]

VIEWS_TO_EXPORT = [
    "vw_dq_table_summary",
    "vw_dq_duplicate_settlements",
    "vw_reconciliation_detail",
    "vw_reconciliation_summary",
    "vw_loan_dpd_status",
    "vw_dpd_bucket_summary",
    "vw_par_by_segment",
]


def run_pipeline():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    for sql_file in SQL_FILES:
        path = SQL_DIR / sql_file
        cur.executescript(path.read_text(encoding="utf-8"))
        print(f"Executed {sql_file}")

    conn.commit()

    for view in VIEWS_TO_EXPORT:
        cur.execute(f"SELECT * FROM {view}")
        rows = cur.fetchall()
        headers = [desc[0] for desc in cur.description]

        out_path = OUT_DIR / f"{view}.csv"
        with open(out_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            writer.writerows(rows)

    print(f"\nExported {len(VIEWS_TO_EXPORT)} analysis views to {OUT_DIR}\n")

    # Print executive summaries
    for title, view in [
        ("RECONCILIATION SUMMARY", "vw_reconciliation_summary"),
        ("DPD BUCKET SUMMARY", "vw_dpd_bucket_summary"),
        ("TOP RISK SEGMENTS (PAR 30)", "vw_par_by_segment"),
    ]:
        print(f"=== {title} ===")
        cur.execute(f"SELECT * FROM {view} LIMIT 6")
        headers = [desc[0] for desc in cur.description]
        print(" | ".join(headers))
        print("-" * 80)
        for row in cur.fetchall():
            print(" | ".join(str(x) for x in row))
        print()

    conn.close()


if __name__ == "__main__":
    run_pipeline()