-- ============================================================
-- 01. DATA QUALITY & INTEGRITY AUDIT
-- ============================================================

DROP VIEW IF EXISTS vw_dq_table_summary;
CREATE VIEW vw_dq_table_summary AS
SELECT 'customers' AS table_name, COUNT(*) AS row_count FROM customers
UNION ALL
SELECT 'loans', COUNT(*) FROM loans
UNION ALL
SELECT 'repayment_schedules', COUNT(*) FROM repayment_schedules
UNION ALL
SELECT 'ledger_transactions', COUNT(*) FROM ledger_transactions
UNION ALL
SELECT 'gateway_settlements', COUNT(*) FROM gateway_settlements;

DROP VIEW IF EXISTS vw_dq_duplicate_settlements;
CREATE VIEW vw_dq_duplicate_settlements AS
SELECT
    txn_id,
    COUNT(*) AS settlement_count,
    ROUND(SUM(gross_amount), 2) AS total_gross_settled,
    ROUND(SUM(net_settled_amount), 2) AS total_net_settled,
    MIN(settlement_date) AS first_settlement_date,
    MAX(settlement_date) AS last_settlement_date
FROM gateway_settlements
GROUP BY txn_id
HAVING COUNT(*) > 1;