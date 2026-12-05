-- ============================================================
-- 03. CREDIT RISK, DPD BUCKETS & PAR ANALYSIS
-- ============================================================

DROP VIEW IF EXISTS vw_loan_dpd_status;
CREATE VIEW vw_loan_dpd_status AS
WITH loan_metrics AS (
    SELECT
        rs.loan_id,
        SUM(rs.due_amount) AS total_payable,
        SUM(rs.paid_amount) AS total_paid,
        ROUND(SUM(rs.due_amount - rs.paid_amount), 2) AS outstanding_balance,
        ROUND(SUM(
            CASE
                WHEN rs.due_date <= '2026-11-30' AND rs.paid_amount < rs.due_amount
                THEN rs.due_amount - rs.paid_amount
                ELSE 0
            END
        ), 2) AS overdue_amount,
        MAX(
            CASE
                WHEN rs.due_date <= '2026-11-30' AND rs.paid_amount < rs.due_amount
                THEN CAST(julianday('2026-11-30') - julianday(rs.due_date) AS INTEGER)
                ELSE 0
            END
        ) AS max_dpd
    FROM repayment_schedules rs
    GROUP BY rs.loan_id
)
SELECT
    l.loan_id,
    l.customer_id,
    c.credit_score_band,
    c.acquisition_channel,
    c.city_tier,
    l.disbursement_date,
    strftime('%Y-%m', l.disbursement_date) AS disbursement_cohort,
    l.principal_amount,
    l.interest_rate,
    l.tenure_months,
    l.loan_status,
    m.outstanding_balance,
    m.overdue_amount,
    m.max_dpd,
    CASE
        WHEN m.max_dpd = 0 THEN '0 - Current'
        WHEN m.max_dpd BETWEEN 1 AND 30 THEN '1 - 1-30 DPD'
        WHEN m.max_dpd BETWEEN 31 AND 60 THEN '2 - 31-60 DPD'
        WHEN m.max_dpd BETWEEN 61 AND 90 THEN '3 - 61-90 DPD'
        ELSE '4 - 90+ DPD'
    END AS dpd_bucket
FROM loans l
JOIN customers c ON l.customer_id = c.customer_id
JOIN loan_metrics m ON l.loan_id = m.loan_id;

DROP VIEW IF EXISTS vw_dpd_bucket_summary;
CREATE VIEW vw_dpd_bucket_summary AS
SELECT
    dpd_bucket,
    COUNT(*) AS loan_count,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM vw_loan_dpd_status), 2) AS pct_loans,
    ROUND(SUM(principal_amount), 2) AS total_disbursed,
    ROUND(SUM(outstanding_balance), 2) AS total_outstanding,
    ROUND(SUM(overdue_amount), 2) AS total_overdue
FROM vw_loan_dpd_status
GROUP BY dpd_bucket
ORDER BY dpd_bucket;

DROP VIEW IF EXISTS vw_par_by_segment;
CREATE VIEW vw_par_by_segment AS
SELECT
    credit_score_band,
    acquisition_channel,
    COUNT(*) AS total_loans,
    ROUND(SUM(outstanding_balance), 2) AS total_outstanding,
    ROUND(SUM(CASE WHEN max_dpd > 30 THEN outstanding_balance ELSE 0 END), 2) AS par30_exposure,
    ROUND(100.0 * SUM(CASE WHEN max_dpd > 30 THEN outstanding_balance ELSE 0 END) / NULLIF(SUM(outstanding_balance), 0), 2) AS par30_pct,
    ROUND(SUM(CASE WHEN max_dpd > 90 THEN outstanding_balance ELSE 0 END), 2) AS par90_exposure,
    ROUND(100.0 * SUM(CASE WHEN max_dpd > 90 THEN outstanding_balance ELSE 0 END) / NULLIF(SUM(outstanding_balance), 0), 2) AS par90_pct
FROM vw_loan_dpd_status
GROUP BY credit_score_band, acquisition_channel
ORDER BY par30_pct DESC;