# FinTech Payment Reconciliation & Credit Risk Analytics

An end-to-end SQL, Python, and Excel analytics project auditing a digital lending and payments platform across **910 loans (₹9.53 Cr disbursed)** and **6,144 payment/settlement events**. The pipeline reconciles internal ledger records against external payment gateway settlements to isolate revenue leakage, and models loan-level **Days Past Due (DPD)** and **Portfolio at Risk (PAR 30 / PAR 90)** across borrower segments.

---

## Business Problems Solved
1. **Payment Reconciliation & Revenue Leakage:** Detect missing gateway payouts, duplicate settlement callbacks, short-settlements, delayed payouts (>2 days), and orphan gateway entries.
2. **Credit Risk & Delinquency Monitoring:** Classify the active loan book into standard DPD buckets (`Current`, `1–30`, `31–60`, `61–90`, `90+ DPD`) and identify which credit tiers and acquisition channels drive defaults.

---

## Architecture & Tech Stack
* **Database & Data Generation:** Python (`sqlite3`, `csv`, `pathlib`) generating a 5-table relational schema (`customers`, `loans`, `repayment_schedules`, `ledger_transactions`, `gateway_settlements`)
* **Analytics Layer:** Modular SQLite views using CTEs, `LEFT` anti-joins, `UNION ALL` full-reconciliation patterns, and `julianday()` aging logic
* **Executive Reporting:** Automated Excel workbook (`openpyxl`) featuring KPI summary cards, embedded charts, conditional risk formatting, and a filtered `Recon_Exceptions` audit tab

```text
fintech-reconciliation-risk-analytics/
├── data/
│   ├── raw/                  # Normalized source CSVs
│   ├── processed/            # Exported SQL view outputs
│   └── fintech_analytics.db  # SQLite relational database
├── scripts/
│   ├── generate_data.py      # Reproducible dataset & schema generator
│   ├── run_analysis.py       # Executes SQL views & exports CSVs
│   └── build_dashboard.py    # Builds executive Excel KPI workbook
├── sql/
│   ├── 01_data_quality_audit.sql
│   ├── 02_payment_reconciliation.sql
│   └── 03_delinquency_par_analysis.sql
└── dashboard/
    └── fintech_kpi_dashboard.xlsx