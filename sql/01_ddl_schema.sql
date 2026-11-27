CREATE TABLE CUST_PROFILE_DIM (
    customer_id        VARCHAR2(20) PRIMARY KEY,
    customer_age       NUMBER(3),
    customer_gender    VARCHAR2(10),
    customer_country   VARCHAR2(10),
    account_age_days   NUMBER(6),
    credit_score       NUMBER(4),
    num_cards_held     NUMBER(3)
);

CREATE TABLE CARD_ACCOUNT_DIM (
    card_id            VARCHAR2(20) PRIMARY KEY,
    customer_id        VARCHAR2(20) REFERENCES CUST_PROFILE_DIM(customer_id),
    credit_limit       NUMBER(12, 2)
);

CREATE TABLE MERCHANT_INFO_DIM (
    merchant_id        VARCHAR2(20) PRIMARY KEY,
    merchant_category  VARCHAR2(50),
    merchant_country   VARCHAR2(10),
    high_risk_country  NUMBER(1)
);

CREATE TABLE TXN_TIME_DIM (
    time_id            VARCHAR2(12) PRIMARY KEY,
    trans_date         DATE,
    trans_hour         NUMBER(2),
    day_of_week        VARCHAR2(15),
    week_of_year       NUMBER(2),
    month_num          NUMBER(2),
    is_weekend         NUMBER(1),
    is_midnight_window NUMBER(1)
);

CREATE TABLE TXN_FACT_LEDGER (
    transaction_id            VARCHAR2(30) PRIMARY KEY,
    customer_id               VARCHAR2(20) REFERENCES CUST_PROFILE_DIM(customer_id),
    card_id                   VARCHAR2(20) REFERENCES CARD_ACCOUNT_DIM(card_id),
    merchant_id               VARCHAR2(20) REFERENCES MERCHANT_INFO_DIM(merchant_id),
    time_id                   VARCHAR2(12) REFERENCES TXN_TIME_DIM(time_id),
    trans_ts                  TIMESTAMP,
    transaction_amount        NUMBER(12, 2),
    amount_vs_avg_ratio       NUMBER(10, 4),
    distance_from_home_km     NUMBER(10, 2),
    distance_from_last_tx_km  NUMBER(10, 2),
    international_transaction NUMBER(1),
    card_present              NUMBER(1),
    transaction_channel       VARCHAR2(30),
    failed_auth_attempts_24h  NUMBER(4),
    device_change_7d          NUMBER(1),
    billing_shipping_mismatch NUMBER(1),
    seconds_since_prev_tx     NUMBER(12, 1),
    is_midnight_window        NUMBER(1),
    rule1_outlier             NUMBER(1),
    rule2_midnight            NUMBER(1),
    rule3_velocity            NUMBER(1),
    rule4_geo_ato             NUMBER(1),
    rules_triggered_count     NUMBER(2),
    triggered_rules           VARCHAR2(100),
    is_flagged                NUMBER(1),
    strict_flag               NUMBER(1),
    is_fraud                  NUMBER(1),
    fraud_type                VARCHAR2(40),
    fraud_amount_lost         NUMBER(12, 2),
    drift_phase_name          VARCHAR2(40)
);

CREATE INDEX idx_ledger_card_ts ON TXN_FACT_LEDGER(card_id, trans_ts);
CREATE INDEX idx_ledger_flags ON TXN_FACT_LEDGER(is_fraud, is_flagged);