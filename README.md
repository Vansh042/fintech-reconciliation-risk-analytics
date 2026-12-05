# FinTech Payment Reconciliation & Credit Risk Analytics

**Live Interactive Dashboard:** [Open Streamlit App](https://fintech-reconciliation-risk-analytics.streamlit.app/)

An end-to-end SQL, Python, Excel, and Streamlit analytics project auditing a digital lending and payments platform across **910 loans (₹9.53 Cr disbursed)** and **6,144 payment/settlement events**. The pipeline reconciles internal ledger records against external payment gateway settlements to isolate revenue leakage, and models loan-level **Days Past Due (DPD)** and **Portfolio at Risk (PAR 30 / PAR 90)** across borrower segments.

---

## Dashboard Preview
![FinTech Reconciliation & Credit Risk Dashboard](dashboard/dashboard_preview.png)

---

## Business Problems Solved
1. **Payment Reconciliation & Revenue Leakage:** Detect missing gateway payouts, duplicate settlement callbacks, short-settlements, delayed payouts (>2 days), and orphan gateway entries.
2. **Credit Risk & Delinquency Monitoring:** Classify the active loan book into standard DPD buckets (`Current`, `1–30`, `31–60`, `61–90`, `90+ DPD`) and identify which credit tiers and acquisition channels drive defaults.

---

## Architecture & Tech Stack
- **Database & Data Generation:** Python (`sqlite3`, `csv`, `pathlib`) generating a 5-table relational schema (`customers`, `loans`, `repayment_schedules`, `ledger_transactions`, `gateway_settlements`)
- **Analytics Layer:** Modular SQLite views using CTEs, `LEFT` anti-joins, `UNION ALL` full-reconciliation patterns, and `julianday()` aging logic
- **Executive Excel Reporting:** Automated workbook (`openpyxl`) featuring KPI summary cards, embedded charts, conditional risk formatting, and a filtered `Recon_Exceptions` audit tab
- **Interactive Web Dashboard:** Streamlit and Plotly (`app.py`) with dynamic sidebar filters (credit band, channel, city tier, payment mode), interactive charts, and one-click CSV export for filtered reconciliation exceptions

    fintech-reconciliation-risk-analytics/
    ├── app.py                        # Interactive Streamlit & Plotly dashboard
    ├── requirements.txt              # Python dependencies for web app
    ├── data/
    │   ├── raw/                      # Normalized source CSVs
    │   ├── processed/                # Exported SQL view outputs
    │   └── fintech_analytics.db      # SQLite relational database
    ├── scripts/
    │   ├── generate_data.py          # Reproducible dataset & schema generator
    │   ├── run_analysis.py           # Executes SQL views & exports CSVs
    │   └── build_dashboard.py        # Builds executive Excel KPI workbook
    ├── sql/
    │   ├── 01_data_quality_audit.sql
    │   ├── 02_payment_reconciliation.sql
    │   └── 03_delinquency_par_analysis.sql
    └── dashboard/
        ├── fintech_kpi_dashboard.xlsx
        └── dashboard_preview.png

---

## Key Findings (As of 2026-11-30)

### 1. Payment Reconciliation Audit (6,144 Total Events)
- **Match Rate:** **89.47%** (5,497 transactions matched cleanly within T+1.5 days average lag).
- **Total Unreconciled Variance:** **₹36,76,744.86** across 418 exception records.

| Recon Status | Txn Count | % of Total | Ledger Amount (₹) | Settled Gross (₹) | Abs Variance (₹) | Avg Lag (Days) |
|---|---:|---:|---:|---:|---:|---:|
| `MATCHED` | 5,497 | 89.47% | 7,27,45,659.53 | 7,27,45,659.53 | 0.00 | 1.50 |
| `DELAYED_SETTLEMENT` | 229 | 3.73% | 28,39,253.25 | 28,39,253.25 | 0.00 | 6.05 |
| `MISSING_SETTLEMENT` | 205 | 3.34% | 24,47,993.77 | 0.00 | 24,47,993.77 | — |
| `AMOUNT_MISMATCH` | 119 | 1.94% | 16,20,488.06 | 15,99,427.95 | 21,060.11 | 1.49 |
| `DUPLICATE_SETTLEMENT` | 79 | 1.29% | 10,36,123.58 | 20,72,247.16 | 10,36,123.58 | 1.46 |
| `ORPHAN_SETTLEMENT` | 15 | 0.24% | 0.00 | 1,71,567.40 | 1,71,567.40 | — |

### 2. Loan Delinquency & PAR Exposure (910 Loans | ₹2.62 Cr Outstanding)
- **PAR 30:** **24.66%** (₹64,61,370.23 across 160 loans >30 DPD)
- **PAR 90:** **17.72%** (₹46,42,422.12 across 132 loans >90 DPD)

| DPD Bucket | Loan Count | % of Loans | Total Disbursed (₹) | Total Outstanding (₹) | Total Overdue (₹) |
|---|---:|---:|---:|---:|---:|
| `0 - Current` | 694 | 76.26% | 7,28,75,000.00 | 1,67,62,773.64 | 16,055.55 |
| `1 - 1-30 DPD` | 56 | 6.15% | 55,50,000.00 | 29,79,148.34 | 5,34,058.28 |
| `2 - 31-60 DPD` | 12 | 1.32% | 11,25,000.00 | 5,39,803.94 | 1,35,744.90 |
| `3 - 61-90 DPD` | 16 | 1.76% | 22,25,000.00 | 12,79,144.17 | 5,06,456.69 |
| `4 - 90+ DPD` | 132 | 14.51% | 1,35,25,000.00 | 46,42,422.12 | 36,38,901.34 |

### 3. Highest-Risk Borrower Segments
- **Subprime (<680) via Paid Search** has the worst portfolio performance at **61.98% PAR 30** (₹15.20 Lakh at risk) and **44.73% PAR 90**.
- **Paid Search** consistently underperforms across all credit bands—ranking in the top 4 riskiest segments for Subprime (61.98%), Near-Prime (42.40%), and even Prime borrowers (26.16%).

---

## Actionable Recommendations
1. **Automate T+3 Settlement Escalations:** Flag the **205 missing settlements (₹24.48 Lakh)** and **229 delayed payouts (6.05-day avg lag)** automatically at T+3 to recover working capital faster.
2. **Enforce Idempotency on Gateway Webhooks:** Deduplicate settlement callbacks by `txn_id` to eliminate the **79 duplicate postings (₹10.36 Lakh)** inflating gateway totals.
3. **Tighten Paid Search Underwriting:** Pause or cap Paid Search acquisition for Subprime (<680) borrowers and introduce stricter income verification for Near-Prime Paid Search leads.
4. **Prioritize Early-Stage Collections (1–30 DPD):** Intervene on the **56 loans (₹29.79 Lakh outstanding)** currently in the 1–30 DPD bucket before they roll into 90+ DPD.

---

## How to Reproduce Locally

    pip install -r requirements.txt openpyxl
    python scripts/generate_data.py
    python scripts/run_analysis.py
    python scripts/build_dashboard.py
    streamlit run app.py
