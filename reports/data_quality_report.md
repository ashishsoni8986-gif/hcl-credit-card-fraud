# Data Quality & Fraud Rule Evaluation Report

## 1. Dataset Overview & Class Imbalance
- **Source File:** `data/raw/credit_card_fraud_drift_2026.csv`
- **Total Raw Records:** 120,000
- **Clean Records Exported:** 120,000
- **Legitimate Transactions (`is_fraud = 0`):** 108,613 (90.51%)
- **Labelled Fraud Transactions (`is_fraud = 1`):** 11,387 (9.49%)
- **Total Fraud Dollar Volume:** $792,590.73 (Caught by Combined Rules: $478,101.81)

## 2. Edge Cases Handled
- **Exact Duplicate Transactions Removed:** 0
- **Near-Duplicate / Double-Swipe Events Detected (<=60s same card, merchant & amount):** 0
- **Midnight Window Transactions (23:00–03:59):** 24,960
- **Midnight Date-Rollover Bursts Detected (23:xx -> 00:xx within 15 mins):** 0
- **Synthetic Edge-Case Unit Test:** PASSED (Caught 1 duplicate; 23:58 -> 00:02 gap computed as 240s)

## 3. Missing Value Audit
- `dispute_delay_days`: 117,307 missing (97.76%) — expected for non-disputed transactions
- `dispute_event_datetime`: 117,307 missing (97.76%) — expected for non-disputed transactions
- `adjudication_datetime`: 117,307 missing (97.76%) — expected for non-disputed transactions

## 4. Flagged vs Labelled Fraud Evaluation (Precision & Recall)

| Rule / Strategy | Flagged Count | True Positives (TP) | False Positives (FP) | False Negatives (FN) | Precision (%) | Recall (%) | F1-Score (%) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| R1_Outlier | 12,518 | 4,120 | 8,398 | 7,267 | 32.91% | 36.18% | 34.47% |
| R2_Midnight | 5,593 | 1,525 | 4,068 | 9,862 | 27.27% | 13.39% | 17.96% |
| R3_Velocity | 1,244 | 1,233 | 11 | 10,154 | 99.12% | 10.83% | 19.52% |
| R4_Geo_ATO | 1,968 | 1,958 | 10 | 9,429 | 99.49% | 17.20% | 29.32% |
| Combined_Any1 | 16,639 | 5,699 | 10,940 | 5,688 | 34.25% | 50.05% | 40.67% |
| Combined_Strict2 | 3,943 | 2,396 | 1,547 | 8,991 | 60.77% | 21.04% | 31.26% |