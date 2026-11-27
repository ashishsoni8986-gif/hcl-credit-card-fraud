CREATE OR REPLACE VIEW VW_FRAUD_AUDIT_SUMMARY AS
WITH card_velocity AS (
    SELECT
        t.*,
        COUNT(*) OVER (
            PARTITION BY t.card_id
            ORDER BY t.trans_ts
            RANGE BETWEEN INTERVAL '1' HOUR PRECEDING AND CURRENT ROW
        ) AS sql_txns_1hr,
        SUM(t.transaction_amount) OVER (
            PARTITION BY t.card_id
            ORDER BY t.trans_ts
            RANGE BETWEEN INTERVAL '1' HOUR PRECEDING AND CURRENT ROW
        ) AS sql_spend_1hr
    FROM TXN_FACT_LEDGER t
)
SELECT
    v.transaction_id,
    v.customer_id,
    v.card_id,
    v.merchant_id,
    m.merchant_category,
    m.merchant_country,
    v.trans_ts,
    TRUNC(v.trans_ts) AS trans_date,
    EXTRACT(HOUR FROM v.trans_ts) AS trans_hour,
    v.is_midnight_window,
    v.transaction_amount,
    v.amount_vs_avg_ratio,
    v.transaction_channel,
    v.rule1_outlier,
    v.rule2_midnight,
    v.rule3_velocity,
    v.rule4_geo_ato,
    CASE WHEN v.sql_txns_1hr >= 4 OR v.sql_spend_1hr >= 1500 THEN 1 ELSE 0 END AS sql_velocity_flag,
    v.rules_triggered_count,
    v.triggered_rules,
    v.is_flagged,
    v.strict_flag,
    v.is_fraud,
    v.fraud_type,
    v.fraud_amount_lost,
    v.drift_phase_name,
    CASE
        WHEN v.is_flagged = 1 AND v.is_fraud = 1 THEN 'True Positive'
        WHEN v.is_flagged = 1 AND v.is_fraud = 0 THEN 'False Positive'
        WHEN v.is_flagged = 0 AND v.is_fraud = 1 THEN 'False Negative'
        ELSE 'True Negative'
    END AS audit_outcome
FROM card_velocity v
LEFT JOIN MERCHANT_INFO_DIM m ON v.merchant_id = m.merchant_id;

-- Precision and Recall check directly in Oracle SQL
SELECT
    SUM(CASE WHEN is_flagged = 1 AND is_fraud = 1 THEN 1 ELSE 0 END) AS tp,
    SUM(CASE WHEN is_flagged = 1 AND is_fraud = 0 THEN 1 ELSE 0 END) AS fp,
    SUM(CASE WHEN is_flagged = 0 AND is_fraud = 1 THEN 1 ELSE 0 END) AS fn,
    ROUND(SUM(CASE WHEN is_flagged = 1 AND is_fraud = 1 THEN 1 ELSE 0 END) * 100.0 /
          NULLIF(SUM(CASE WHEN is_flagged = 1 THEN 1 ELSE 0 END), 0), 2) AS precision_pct,
    ROUND(SUM(CASE WHEN is_flagged = 1 AND is_fraud = 1 THEN 1 ELSE 0 END) * 100.0 /
          NULLIF(SUM(CASE WHEN is_fraud = 1 THEN 1 ELSE 0 END), 0), 2) AS recall_pct
FROM VW_FRAUD_AUDIT_SUMMARY;