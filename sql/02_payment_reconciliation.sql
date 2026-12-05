-- ============================================================
-- 02. PAYMENT RECONCILIATION ENGINE
-- ============================================================

DROP VIEW IF EXISTS vw_reconciliation_detail;
CREATE VIEW vw_reconciliation_detail AS
WITH settlement_agg AS (
    SELECT
        txn_id,
        COUNT(*) AS settlement_count,
        MIN(settlement_date) AS settlement_date,
        ROUND(SUM(gross_amount), 2) AS settled_gross_amount,
        ROUND(SUM(gateway_fee), 2) AS total_gateway_fee,
        ROUND(SUM(net_settled_amount), 2) AS total_net_settled
    FROM gateway_settlements
    GROUP BY txn_id
),
ledger_to_gateway AS (
    SELECT
        l.txn_id,
        l.loan_id,
        l.txn_date,
        l.payment_mode,
        l.txn_amount AS ledger_amount,
        s.settlement_date,
        COALESCE(s.settlement_count, 0) AS settlement_count,
        COALESCE(s.settled_gross_amount, 0) AS settled_gross_amount,
        COALESCE(s.total_gateway_fee, 0) AS gateway_fee,
        COALESCE(s.total_net_settled, 0) AS net_settled_amount,
        ROUND(l.txn_amount - COALESCE(s.settled_gross_amount, 0), 2) AS gross_variance,
        CASE
            WHEN s.settlement_date IS NOT NULL
            THEN CAST(julianday(s.settlement_date) - julianday(l.txn_date) AS INTEGER)
            ELSE NULL
        END AS settlement_lag_days,
        CASE
            WHEN s.txn_id IS NULL THEN 'MISSING_SETTLEMENT'
            WHEN s.settlement_count > 1 THEN 'DUPLICATE_SETTLEMENT'
            WHEN ABS(l.txn_amount - s.settled_gross_amount) > 0.01 THEN 'AMOUNT_MISMATCH'
            WHEN CAST(julianday(s.settlement_date) - julianday(l.txn_date) AS INTEGER) > 2 THEN 'DELAYED_SETTLEMENT'
            ELSE 'MATCHED'
        END AS recon_status
    FROM ledger_transactions l
    LEFT JOIN settlement_agg s ON l.txn_id = s.txn_id
),
orphan_settlements AS (
    SELECT
        s.txn_id,
        NULL AS loan_id,
        NULL AS txn_date,
        'UNKNOWN' AS payment_mode,
        0.0 AS ledger_amount,
        s.settlement_date,
        s.settlement_count,
        s.settled_gross_amount,
        s.total_gateway_fee AS gateway_fee,
        s.total_net_settled AS net_settled_amount,
        ROUND(0.0 - s.settled_gross_amount, 2) AS gross_variance,
        NULL AS settlement_lag_days,
        'ORPHAN_SETTLEMENT' AS recon_status
    FROM settlement_agg s
    LEFT JOIN ledger_transactions l ON s.txn_id = l.txn_id
    WHERE l.txn_id IS NULL
)
SELECT * FROM ledger_to_gateway
UNION ALL
SELECT * FROM orphan_settlements;

DROP VIEW IF EXISTS vw_reconciliation_summary;
CREATE VIEW vw_reconciliation_summary AS
SELECT
    recon_status,
    COUNT(*) AS txn_count,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM vw_reconciliation_detail), 2) AS pct_of_total,
    ROUND(SUM(ledger_amount), 2) AS total_ledger_amount,
    ROUND(SUM(settled_gross_amount), 2) AS total_settled_gross,
    ROUND(SUM(ABS(gross_variance)), 2) AS total_abs_variance,
    ROUND(AVG(settlement_lag_days), 2) AS avg_lag_days
FROM vw_reconciliation_detail
GROUP BY recon_status
ORDER BY txn_count DESC;