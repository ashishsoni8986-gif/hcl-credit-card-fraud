import csv

PROC = "data/processed"
OUT_SQL = "sql/02_load_sample_data.sql"


def load_csv(name):
    with open(f"{PROC}/{name}", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def q(val):
    return "'" + str(val).replace("'", "''") + "'"


def main():
    facts = load_csv("cleaned_flagged_transactions.csv")

    card_counts = {}
    for r in facts:
        card_counts[r["card_id"]] = card_counts.get(r["card_id"], 0) + 1

    active_cards = {c for c, cnt in card_counts.items() if cnt >= 3}
    selected = [r for r in facts if r["card_id"] in active_cards][:200]
    extra = [r for r in facts if (r["is_flagged"] == "1" or r["is_midnight_window"] == "1")][:100]

    seen_tx = set()
    final_facts = []
    for r in selected + extra:
        if r["transaction_id"] not in seen_tx:
            seen_tx.add(r["transaction_id"])
            final_facts.append(r)

    card_ids = {r["card_id"] for r in final_facts}
    cust_ids = {r["customer_id"] for r in final_facts}
    merch_ids = {r["merchant_id"] for r in final_facts}
    time_ids = {r["time_id"] for r in final_facts}

    cards = [r for r in load_csv("dim_card.csv") if r["card_id"] in card_ids]
    for c in cards:
        cust_ids.add(c["customer_id"])
    custs = [r for r in load_csv("dim_customer.csv") if r["customer_id"] in cust_ids]
    merchs = [r for r in load_csv("dim_merchant.csv") if r["merchant_id"] in merch_ids]
    times = [r for r in load_csv("dim_time.csv") if r["time_id"] in time_ids]

    lines = ["-- Auto-generated Oracle SQL INSERT script (FK-ordered)\n"]

    for r in custs:
        lines.append(
            f"INSERT INTO CUST_PROFILE_DIM VALUES ({q(r['customer_id'])}, {r['customer_age']}, "
            f"{q(r['customer_gender'])}, {q(r['customer_country'])}, {r['account_age_days']}, "
            f"{r['credit_score']}, {r['num_cards_held']});"
        )

    for r in cards:
        lines.append(
            f"INSERT INTO CARD_ACCOUNT_DIM VALUES ({q(r['card_id'])}, {q(r['customer_id'])}, {r['credit_limit']});"
        )

    for r in merchs:
        lines.append(
            f"INSERT INTO MERCHANT_INFO_DIM VALUES ({q(r['merchant_id'])}, {q(r['merchant_category'])}, "
            f"{q(r['merchant_country'])}, {r['high_risk_country']});"
        )

    for r in times:
        lines.append(
            f"INSERT INTO TXN_TIME_DIM VALUES ({q(r['time_id'])}, TO_DATE({q(r['trans_date'])}, 'YYYY-MM-DD'), "
            f"{r['trans_hour']}, {q(r['day_of_week'])}, {r['week_of_year']}, {r['month_num']}, "
            f"{r['is_weekend']}, {r['is_midnight_window']});"
        )

    for r in final_facts:
        lines.append(
            f"INSERT INTO TXN_FACT_LEDGER VALUES ("
            f"{q(r['transaction_id'])}, {q(r['customer_id'])}, {q(r['card_id'])}, {q(r['merchant_id'])}, {q(r['time_id'])}, "
            f"TO_TIMESTAMP({q(r['trans_ts'])}, 'YYYY-MM-DD HH24:MI:SS'), {r['transaction_amount']}, {r['amount_vs_avg_ratio']}, "
            f"{r['distance_from_home_km']}, {r['distance_from_last_tx_km']}, {r['international_transaction']}, "
            f"{r['card_present']}, {q(r['transaction_channel'])}, {r['failed_auth_attempts_24h']}, {r['device_change_7d']}, "
            f"{r['billing_shipping_mismatch']}, {r['seconds_since_prev_tx']}, {r['is_midnight_window']}, "
            f"{r['rule1_outlier']}, {r['rule2_midnight']}, {r['rule3_velocity']}, {r['rule4_geo_ato']}, "
            f"{r['rules_triggered_count']}, {q(r['triggered_rules'])}, {r['is_flagged']}, {r['strict_flag']}, "
            f"{r['is_fraud']}, {q(r['fraud_type'])}, {r['fraud_amount_lost']}, {q(r['drift_phase_name'])});"
        )

    lines.append("COMMIT;")

    with open(OUT_SQL, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"[DONE] Generated {OUT_SQL} with {len(final_facts)} fact rows and all dimension records.")


if __name__ == "__main__":
    main()