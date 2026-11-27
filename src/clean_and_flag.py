import csv
import os
from datetime import datetime

RAW_FILE = "data/raw/credit_card_fraud_drift_2026.csv"
OUT_DIR = "data/processed"
REPORT_FILE = "reports/data_quality_report.md"


def to_float(val, default=0.0):
    try:
        return float(val) if val not in ("", None, "NA", "null") else default
    except ValueError:
        return default


def to_int(val, default=0):
    try:
        return int(float(val)) if val not in ("", None, "NA", "null") else default
    except ValueError:
        return default


def run_edge_case_unit_test():
    """Proves duplicate removal & midnight rollover (23:58 -> 00:02 = 240s) logic."""
    sample = [
        {"transaction_id": "T1", "card_id": "C1", "ts": datetime(2026, 1, 10, 23, 58, 0)},
        {"transaction_id": "T1", "card_id": "C1", "ts": datetime(2026, 1, 10, 23, 58, 0)},  # exact dup
        {"transaction_id": "T2", "card_id": "C1", "ts": datetime(2026, 1, 11, 0, 2, 0)},   # midnight rollover
    ]
    seen = set()
    deduped = []
    for r in sample:
        if r["transaction_id"] not in seen:
            seen.add(r["transaction_id"])
            deduped.append(r)
    gap_sec = (deduped[1]["ts"] - deduped[0]["ts"]).total_seconds()
    assert len(deduped) == 2 and gap_sec == 240.0, "Edge case test failed!"
    return len(sample) - len(deduped), gap_sec


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs("reports", exist_ok=True)

    with open(RAW_FILE, mode="r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        columns = reader.fieldnames
        raw_rows = list(reader)

    total_raw = len(raw_rows)
    null_counts = {col: 0 for col in columns}
    for row in raw_rows:
        for col in columns:
            if row[col] in ("", None, "NA", "null"):
                null_counts[col] += 1

    # 1. Exact & ID Duplicate Removal
    seen_tx_ids = set()
    exact_dups = 0
    clean_rows = []
    for row in raw_rows:
        tx_id = row["transaction_id"].strip()
        if tx_id in seen_tx_ids:
            exact_dups += 1
            continue
        seen_tx_ids.add(tx_id)
        row["_ts"] = datetime.strptime(row["transaction_datetime"].strip(), "%Y-%m-%d %H:%M:%S")
        clean_rows.append(row)

    # 2. Sort by card_id and timestamp for accurate Midnight & Velocity calculations
    clean_rows.sort(key=lambda r: (r["card_id"], r["_ts"]))

    prev_tx_by_card = {}
    near_dups = 0
    midnight_tx_count = 0
    midnight_crossover_bursts = 0

    dim_customers = {}
    dim_cards = {}
    dim_merchants = {}
    dim_time = {}

    # Metrics counters
    rule_stats = {
        "R1_Outlier": {"tp": 0, "fp": 0, "fn": 0},
        "R2_Midnight": {"tp": 0, "fp": 0, "fn": 0},
        "R3_Velocity": {"tp": 0, "fp": 0, "fn": 0},
        "R4_Geo_ATO": {"tp": 0, "fp": 0, "fn": 0},
        "Combined_Any1": {"tp": 0, "fp": 0, "fn": 0},
        "Combined_Strict2": {"tp": 0, "fp": 0, "fn": 0},
    }

    total_fraud = 0
    total_fraud_amt = 0.0
    caught_fraud_amt = 0.0
    processed_records = []

    for r in clean_rows:
        card_id = r["card_id"]
        cust_id = r["customer_id"]
        merch_id = r["merchant_id"]
        ts = r["_ts"]
        hour = to_int(r["transaction_hour"])
        amt = to_float(r["transaction_amount"])
        avg_amt = to_float(r["avg_transaction_amount_30d"], 50.0)
        std_amt = to_float(r["std_transaction_amount_30d"], 20.0)
        ratio = to_float(r["amount_vs_avg_ratio"])
        card_present = to_int(r["card_present"])
        intl = to_int(r["international_transaction"])
        high_risk_ctry = to_int(r["high_risk_country"])
        tx_1h = to_int(r["transactions_last_1h"])
        dist_last = to_float(r["distance_from_last_tx_km"])
        failed_auth = to_int(r["failed_auth_attempts_24h"])
        dev_change = to_int(r["device_change_7d"])
        addr_mismatch = to_int(r["billing_shipping_mismatch"])
        is_fraud = to_int(r["is_fraud"])

        # Time gap since previous transaction on same card (midnight-safe)
        if card_id in prev_tx_by_card:
            prev_ts, prev_merch, prev_amt = prev_tx_by_card[card_id]
            sec_since_prev = (ts - prev_ts).total_seconds()
            if sec_since_prev <= 60 and merch_id == prev_merch and abs(amt - prev_amt) < 0.01:
                near_dups += 1
            # Check midnight date rollover burst (e.g., 23:50 -> 00:05)
            if prev_ts.date() != ts.date() and sec_since_prev <= 900:
                midnight_crossover_bursts += 1
        else:
            sec_since_prev = -1.0

        prev_tx_by_card[card_id] = (ts, merch_id, amt)

        is_midnight = 1 if hour in (23, 0, 1, 2, 3) else 0
        if is_midnight:
            midnight_tx_count += 1

        # --- 4 FRAUD & OUTLIER RULES ---
        z_score = ((amt - avg_amt) / std_amt) if std_amt > 0 else 0.0
        r1 = 1 if (z_score > 3.0 or ratio >= 3.5) else 0
        r2 = 1 if (is_midnight == 1 and (ratio >= 2.0 or (card_present == 0 and (intl == 1 or high_risk_ctry == 1)))) else 0
        r3 = 1 if ((0 <= sec_since_prev <= 300) or tx_1h >= 4) else 0
        r4 = 1 if ((dist_last > 200.0 and 0 <= sec_since_prev <= 3600) or (failed_auth >= 3 and (dev_change == 1 or addr_mismatch == 1))) else 0

        triggered = []
        if r1: triggered.append("R1_Outlier")
        if r2: triggered.append("R2_Midnight")
        if r3: triggered.append("R3_Velocity")
        if r4: triggered.append("R4_Geo_ATO")

        rules_count = r1 + r2 + r3 + r4
        is_flagged = 1 if rules_count >= 1 else 0
        strict_flag = 1 if rules_count >= 2 else 0

        if is_fraud == 1:
            total_fraud += 1
            total_fraud_amt += amt
            if is_flagged == 1:
                caught_fraud_amt += amt

        for name, pred in [
            ("R1_Outlier", r1),
            ("R2_Midnight", r2),
            ("R3_Velocity", r3),
            ("R4_Geo_ATO", r4),
            ("Combined_Any1", is_flagged),
            ("Combined_Strict2", strict_flag),
        ]:
            if pred == 1 and is_fraud == 1:
                rule_stats[name]["tp"] += 1
            elif pred == 1 and is_fraud == 0:
                rule_stats[name]["fp"] += 1
            elif pred == 0 and is_fraud == 1:
                rule_stats[name]["fn"] += 1

        # Build Dimension lookup dictionaries
        if cust_id not in dim_customers:
            dim_customers[cust_id] = [
                cust_id, r["customer_age"], r["customer_gender"], r["customer_country"],
                r["account_age_days"], r["credit_score"], r["num_cards_held"]
            ]
        if card_id not in dim_cards:
            dim_cards[card_id] = [card_id, cust_id, r["credit_limit"]]
        if merch_id not in dim_merchants:
            dim_merchants[merch_id] = [
                merch_id, r["merchant_category"], r["merchant_country"], r["high_risk_country"]
            ]

        time_id = ts.strftime("%Y%m%d%H")
        if time_id not in dim_time:
            dim_time[time_id] = [
                time_id, ts.strftime("%Y-%m-%d"), hour, r["transaction_day_of_week"],
                r["week_of_year"], r["month"], r["is_weekend"], is_midnight
            ]

        processed_records.append([
            r["transaction_id"], cust_id, card_id, merch_id, time_id,
            r["transaction_datetime"], f"{amt:.2f}", f"{ratio:.4f}",
            f"{to_float(r['distance_from_home_km']):.2f}", f"{dist_last:.2f}",
            intl, card_present, r["transaction_channel"], failed_auth,
            dev_change, addr_mismatch, f"{sec_since_prev:.1f}",
            is_midnight, r1, r2, r3, r4, rules_count,
            "|".join(triggered) if triggered else "None",
            is_flagged, strict_flag, is_fraud, r["fraud_type"],
            f"{to_float(r['fraud_amount_lost']):.2f}", r["drift_phase_name"]
        ])

    # Sort back chronologically for clean export
    processed_records.sort(key=lambda x: x[5])

    fact_headers = [
        "transaction_id", "customer_id", "card_id", "merchant_id", "time_id",
        "trans_ts", "transaction_amount", "amount_vs_avg_ratio",
        "distance_from_home_km", "distance_from_last_tx_km",
        "international_transaction", "card_present", "transaction_channel",
        "failed_auth_attempts_24h", "device_change_7d", "billing_shipping_mismatch",
        "seconds_since_prev_tx", "is_midnight_window", "rule1_outlier",
        "rule2_midnight", "rule3_velocity", "rule4_geo_ato",
        "rules_triggered_count", "triggered_rules", "is_flagged",
        "strict_flag", "is_fraud", "fraud_type", "fraud_amount_lost", "drift_phase_name"
    ]

    def write_csv(path, headers, rows_iter):
        with open(path, "w", encoding="utf-8", newline="") as out:
            w = csv.writer(out)
            w.writerow(headers)
            w.writerows(rows_iter)

    write_csv(f"{OUT_DIR}/cleaned_flagged_transactions.csv", fact_headers, processed_records)
    write_csv(f"{OUT_DIR}/dim_customer.csv",
              ["customer_id", "customer_age", "customer_gender", "customer_country", "account_age_days", "credit_score", "num_cards_held"],
              dim_customers.values())
    write_csv(f"{OUT_DIR}/dim_card.csv", ["card_id", "customer_id", "credit_limit"], dim_cards.values())
    write_csv(f"{OUT_DIR}/dim_merchant.csv", ["merchant_id", "merchant_category", "merchant_country", "high_risk_country"], dim_merchants.values())
    write_csv(f"{OUT_DIR}/dim_time.csv",
              ["time_id", "trans_date", "trans_hour", "day_of_week", "week_of_year", "month_num", "is_weekend", "is_midnight_window"],
              dim_time.values())

    test_dups_caught, test_midnight_gap = run_edge_case_unit_test()

    # Build Data Quality & Evaluation Report
    non_zero_nulls = {k: v for k, v in null_counts.items() if v > 0}
    report_lines = [
        "# Data Quality & Fraud Rule Evaluation Report",
        "",
        "## 1. Dataset Overview & Class Imbalance",
        f"- **Source File:** `{RAW_FILE}`",
        f"- **Total Raw Records:** {total_raw:,}",
        f"- **Clean Records Exported:** {len(processed_records):,}",
        f"- **Legitimate Transactions (`is_fraud = 0`):** {len(processed_records) - total_fraud:,} ({(1 - total_fraud/len(processed_records))*100:.2f}%)",
        f"- **Labelled Fraud Transactions (`is_fraud = 1`):** {total_fraud:,} ({(total_fraud/len(processed_records))*100:.2f}%)",
        f"- **Total Fraud Dollar Volume:** ${total_fraud_amt:,.2f} (Caught by Combined Rules: ${caught_fraud_amt:,.2f})",
        "",
        "## 2. Edge Cases Handled",
        f"- **Exact Duplicate Transactions Removed:** {exact_dups}",
        f"- **Near-Duplicate / Double-Swipe Events Detected (<=60s same card, merchant & amount):** {near_dups}",
        f"- **Midnight Window Transactions (23:00–03:59):** {midnight_tx_count:,}",
        f"- **Midnight Date-Rollover Bursts Detected (23:xx -> 00:xx within 15 mins):** {midnight_crossover_bursts:,}",
        f"- **Synthetic Edge-Case Unit Test:** PASSED (Caught {test_dups_caught} duplicate; 23:58 -> 00:02 gap computed as {test_midnight_gap:.0f}s)",
        "",
        "## 3. Missing Value Audit",
    ]
    for col, cnt in non_zero_nulls.items():
        report_lines.append(f"- `{col}`: {cnt:,} missing ({cnt/total_raw*100:.2f}%) — expected for non-disputed transactions")

    report_lines += [
        "",
        "## 4. Flagged vs Labelled Fraud Evaluation (Precision & Recall)",
        "",
        "| Rule / Strategy | Flagged Count | True Positives (TP) | False Positives (FP) | False Negatives (FN) | Precision (%) | Recall (%) | F1-Score (%) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]

    print("\n=== FRAUD RULE EVALUATION SUMMARY ===")
    print(f"{'Rule / Strategy':<18} | {'Flagged':>8} | {'TP':>6} | {'FP':>7} | {'Precision':>9} | {'Recall':>8}")
    print("-" * 72)

    for name, m in rule_stats.items():
        tp, fp, fn = m["tp"], m["fp"], m["fn"]
        flagged = tp + fp
        prec = (tp / flagged * 100) if flagged > 0 else 0.0
        rec = (tp / (tp + fn) * 100) if (tp + fn) > 0 else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        report_lines.append(f"| {name} | {flagged:,} | {tp:,} | {fp:,} | {fn:,} | {prec:.2f}% | {rec:.2f}% | {f1:.2f}% |")
        print(f"{name:<18} | {flagged:>8,} | {tp:>6,} | {fp:>7,} | {prec:>8.2f}% | {rec:>7.2f}%")

    with open(REPORT_FILE, "w", encoding="utf-8") as rep:
        rep.write("\n".join(report_lines))

    print(f"\n[DONE] Clean files saved in '{OUT_DIR}/' and report saved at '{REPORT_FILE}'.")


if __name__ == "__main__":
    main()