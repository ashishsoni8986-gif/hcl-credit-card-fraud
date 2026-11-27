OPTIONS (SKIP=1)
LOAD DATA
INFILE 'data/processed/cleaned_flagged_transactions.csv'
INTO TABLE TXN_FACT_LEDGER
TRUNCATE
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    transaction_id, customer_id, card_id, merchant_id, time_id,
    trans_ts TIMESTAMP "YYYY-MM-DD HH24:MI:SS",
    transaction_amount, amount_vs_avg_ratio,
    distance_from_home_km, distance_from_last_tx_km,
    international_transaction, card_present, transaction_channel,
    failed_auth_attempts_24h, device_change_7d, billing_shipping_mismatch,
    seconds_since_prev_tx, is_midnight_window, rule1_outlier,
    rule2_midnight, rule3_velocity, rule4_geo_ato,
    rules_triggered_count, triggered_rules, is_flagged,
    strict_flag, is_fraud, fraud_type, fraud_amount_lost, drift_phase_name
)