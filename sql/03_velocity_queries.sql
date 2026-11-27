-- 1. Rolling 15-min and 1-hr velocity check per card (midnight rollover safe)
SELECT
    transaction_id,
    card_id,
    trans_ts,
    transaction_amount,
    COUNT(*) OVER (
        PARTITION BY card_id
        ORDER BY trans_ts
        RANGE BETWEEN INTERVAL '15' MINUTE PRECEDING AND CURRENT ROW
    ) AS txns_in_15min,
    SUM(transaction_amount) OVER (
        PARTITION BY card_id
        ORDER BY trans_ts
        RANGE BETWEEN INTERVAL '1' HOUR PRECEDING AND CURRENT ROW
    ) AS spend_in_1hr,
    LAG(trans_ts) OVER (PARTITION BY card_id ORDER BY trans_ts) AS prev_txn_ts,
    is_fraud
FROM TXN_FACT_LEDGER
ORDER BY card_id, trans_ts
FETCH FIRST 50 ROWS ONLY;

-- 2. Hourly and Midnight fraud rate distribution
SELECT
    EXTRACT(HOUR FROM trans_ts) AS txn_hour,
    COUNT(*) AS total_txns,
    SUM(is_flagged) AS flagged_txns,
    SUM(is_fraud) AS labelled_frauds,
    ROUND(SUM(is_fraud) * 100.0 / COUNT(*), 2) AS actual_fraud_pct
FROM TXN_FACT_LEDGER
GROUP BY EXTRACT(HOUR FROM trans_ts)
ORDER BY txn_hour;