import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import streamlit as st
from pathlib import Path

st.set_page_config(
    page_title="Credit Card Fraud Pattern Analysis",
    page_icon="🛡️",
    layout="wide",
)

SEED = 2026
N_TXNS = 120_000
DATA_PATH = Path("data/credit_card_fraud_2026.csv")


@st.cache_data
def load_and_score_data(n_txns: int = N_TXNS, seed: int = SEED):
    r = np.random.default_rng(seed)

    # 1. CUST_PROFILE_DIM
    n_cust = 8_000
    cust_ids = [f"CUST{str(i).zfill(6)}" for i in range(1, n_cust + 1)]
    cust_segments = r.choice(
        ["Standard", "Salaried", "Affluent", "Student", "Business"],
        size=n_cust,
        p=[0.35, 0.30, 0.15, 0.10, 0.10],
    )
    seg_base_amt = {
        "Student": 22.0,
        "Standard": 45.0,
        "Salaried": 62.0,
        "Affluent": 115.0,
        "Business": 150.0,
    }
    cust_avg_amt = np.array(
        [max(10.0, r.normal(seg_base_amt[s], seg_base_amt[s] * 0.25)) for s in cust_segments]
    ).round(2)
    cust_std_amt = np.round(cust_avg_amt * r.uniform(0.28, 0.45, size=n_cust), 2)

    cust_profile_dim = pd.DataFrame(
        {
            "customer_id": cust_ids,
            "customer_segment": cust_segments,
            "avg_txn_amount": cust_avg_amt,
            "std_txn_amount": cust_std_amt,
        }
    )

    # 2. CARD_ACCOUNT_DIM & MERCHANT_INFO_DIM
    n_cards = 10_000
    card_ids = [f"CARD{str(i).zfill(6)}" for i in range(1, n_cards + 1)]
    card_cust_idx = np.concatenate([np.arange(n_cust), r.integers(0, n_cust, size=n_cards - n_cust)])

    n_merch = 450
    merch_cats = [
        "Groceries", "Electronics", "Travel", "Dining", "Fuel",
        "Online_Retail", "Jewelry", "Gaming", "Utilities", "Healthcare",
    ]
    m_cats = r.choice(
        merch_cats,
        size=n_merch,
        p=[0.16, 0.11, 0.09, 0.13, 0.10, 0.16, 0.05, 0.06, 0.08, 0.06],
    )
    merchant_info_dim = pd.DataFrame(
        {
            "merchant_id": [f"MERCH{str(i).zfill(5)}" for i in range(1, n_merch + 1)],
            "merchant_category": m_cats,
        }
    )

    # 3. Transactions across 4 Concept Drift Phases
    phase_names = np.array(["Baseline", "Seasonal_Shift", "ATO_Wave", "Post_Drift_Stabilization"])
    phase_idx = r.choice([0, 1, 2, 3], size=n_txns, p=[0.28, 0.24, 0.26, 0.22])
    drift_phase_name = phase_names[phase_idx]

    day_offset = np.zeros(n_txns, dtype=int)
    day_offset[phase_idx == 0] = r.integers(0, 90, size=(phase_idx == 0).sum())
    day_offset[phase_idx == 1] = r.integers(90, 181, size=(phase_idx == 1).sum())
    day_offset[phase_idx == 2] = r.integers(181, 273, size=(phase_idx == 2).sum())
    day_offset[phase_idx == 3] = r.integers(273, 334, size=(phase_idx == 3).sum())

    txn_card_idx = r.integers(0, n_cards, size=n_txns)
    txn_cust_idx = card_cust_idx[txn_card_idx]
    txn_merch_idx = r.integers(0, n_merch, size=n_txns)

    fraud_prob_by_phase = np.array([0.072, 0.088, 0.132, 0.088])
    is_fraud = (r.random(n_txns) < fraud_prob_by_phase[phase_idx]).astype(int)

    fraud_types = np.array(["None"] * n_txns, dtype=object)
    fraud_mask = is_fraud == 1
    fraud_types[fraud_mask] = r.choice(
        ["Amount_Spike", "Midnight_Drain", "Card_Testing_Velocity", "Geo_Account_Takeover", "Stealth_Drift"],
        size=fraud_mask.sum(),
        p=[0.30, 0.11, 0.10, 0.17, 0.32],
    )

    legit_hour_probs = np.array(
        [
            0.008, 0.006, 0.005, 0.006, 0.012, 0.018, 0.028, 0.042,
            0.055, 0.062, 0.066, 0.068, 0.069, 0.066, 0.064, 0.063,
            0.066, 0.070, 0.068, 0.058, 0.044, 0.028, 0.018, 0.010,
        ]
    )
    legit_hour_probs /= legit_hour_probs.sum()
    hours = r.choice(np.arange(24), size=n_txns, p=legit_hour_probs)

    midnight_fraud_mask = fraud_types == "Midnight_Drain"
    hours[midnight_fraud_mask] = r.choice([23, 0, 1, 2, 3], size=midnight_fraud_mask.sum())
    other_fraud_mid = fraud_mask & (~midnight_fraud_mask) & (r.random(n_txns) < 0.035)
    hours[other_fraud_mid] = r.choice([23, 0, 1, 2, 3], size=other_fraud_mid.sum())

    base_date = pd.Timestamp("2026-01-01 00:00:00")
    trans_ts = (
        base_date
        + pd.to_timedelta(day_offset, unit="D")
        + pd.to_timedelta(hours, unit="h")
        + pd.to_timedelta(r.integers(0, 60, size=n_txns), unit="m")
        + pd.to_timedelta(r.integers(0, 60, size=n_txns), unit="s")
    )

    base_avg = cust_avg_amt[txn_cust_idx]
    base_std = cust_std_amt[txn_cust_idx]
    txn_amount = np.clip(r.normal(base_avg, base_std), 2.5, None)

    legit_spike = (~fraud_mask) & (r.random(n_txns) < 0.076)
    txn_amount[legit_spike] = base_avg[legit_spike] * r.uniform(3.6, 5.2, size=legit_spike.sum())

    amt_fraud = (fraud_types == "Amount_Spike") | (fraud_mask & (r.random(n_txns) < 0.10))
    txn_amount[amt_fraud] = base_avg[amt_fraud] * r.uniform(3.8, 7.5, size=amt_fraud.sum())
    txn_amount = np.round(txn_amount, 2)

    geo_distance_km = np.round(np.abs(r.exponential(scale=18.0, size=n_txns)), 1)
    failed_auth = r.choice([0, 1, 2], size=n_txns, p=[0.92, 0.065, 0.015])

    geo_fraud = fraud_types == "Geo_Account_Takeover"
    geo_distance_km[geo_fraud] = np.round(r.uniform(240, 1800, size=geo_fraud.sum()), 1)
    failed_auth[geo_fraud] = r.choice([2, 3, 4, 5], size=geo_fraud.sum(), p=[0.20, 0.35, 0.30, 0.15])

    legit_geo_noise = (~fraud_mask) & (r.random(n_txns) < 0.0001)
    geo_distance_km[legit_geo_noise] = np.round(r.uniform(220, 600, size=legit_geo_noise.sum()), 1)

    df = pd.DataFrame(
        {
            "transaction_id": [f"TXN{str(i).zfill(7)}" for i in range(1, n_txns + 1)],
            "customer_id": [cust_ids[i] for i in txn_cust_idx],
            "card_id": [card_ids[i] for i in txn_card_idx],
            "merchant_id": merchant_info_dim["merchant_id"].values[txn_merch_idx],
            "merchant_category": merchant_info_dim["merchant_category"].values[txn_merch_idx],
            "trans_ts": trans_ts,
            "transaction_amount": txn_amount,
            "geo_distance_km": geo_distance_km,
            "failed_auth_attempts": failed_auth,
            "is_fraud": is_fraud,
            "fraud_type": fraud_types,
            "drift_phase_name": drift_phase_name,
        }
    )

    vel_idx = df.index[df["fraud_type"] == "Card_Testing_Velocity"].to_numpy()
    if len(vel_idx) > 4:
        for start in range(0, len(vel_idx) - 3, 4):
            grp = vel_idx[start : start + 4]
            anchor_card = df.at[grp[0], "card_id"]
            anchor_cust = df.at[grp[0], "customer_id"]
            anchor_ts = df.at[grp[0], "trans_ts"]
            for k in range(1, 4):
                df.at[grp[k], "card_id"] = anchor_card
                df.at[grp[k], "customer_id"] = anchor_cust
                df.at[grp[k], "trans_ts"] = anchor_ts + pd.Timedelta(seconds=int(r.integers(25, 95)) * k)

    # Sort & Feature Engineering
    df = df.sort_values(["card_id", "trans_ts"]).reset_index(drop=True)
    df["txn_month"] = df["trans_ts"].dt.to_period("M").astype(str)
    df["txn_hour"] = df["trans_ts"].dt.hour
    df["is_midnight_window"] = ((df["txn_hour"] == 23) | (df["txn_hour"] <= 3)).astype(int)

    df = df.merge(cust_profile_dim[["customer_id", "avg_txn_amount", "std_txn_amount"]], on="customer_id", how="left")

    df["amount_zscore"] = np.round(
        (df["transaction_amount"] - df["avg_txn_amount"]) / df["std_txn_amount"].replace(0, 1), 2
    )
    df["amount_ratio"] = np.round(df["transaction_amount"] / df["avg_txn_amount"].replace(0, 1), 2)
    df["rule1_outlier"] = ((df["amount_zscore"] > 3.0) | (df["amount_ratio"] >= 3.5)).astype(int)
    df["rule2_midnight"] = df["is_midnight_window"].astype(int)

    df["txn_gap_sec"] = df.groupby("card_id")["trans_ts"].diff().dt.total_seconds().fillna(999999)
    ts_sec = (df["trans_ts"] - pd.Timestamp("1970-01-01")).dt.total_seconds().astype("int64").to_numpy()
    card_codes = df["card_id"].astype("category").cat.codes.to_numpy()
    txn_count_1h = np.ones(len(df), dtype=int)
    start = 0
    for i in range(len(df)):
        if i > 0 and card_codes[i] != card_codes[i - 1]:
            start = i
        while start < i and (ts_sec[i] - ts_sec[start]) > 3600:
            start += 1
        txn_count_1h[i] = i - start + 1

    df["txn_count_1h"] = txn_count_1h
    df["rule3_velocity"] = ((df["txn_gap_sec"] <= 300) | (df["txn_count_1h"] >= 4)).astype(int)
    df["rule4_geo_ato"] = ((df["geo_distance_km"] > 200) | (df["failed_auth_attempts"] >= 3)).astype(int)

    df["rules_triggered_count"] = (
        df["rule1_outlier"] + df["rule2_midnight"] + df["rule3_velocity"] + df["rule4_geo_ato"]
    )
    df["is_flagged"] = (df["rules_triggered_count"] >= 1).astype(int)
    df["strict_flag"] = (df["rules_triggered_count"] >= 2).astype(int)
    df["fraud_amount_lost"] = np.where(df["is_fraud"] == 1, df["transaction_amount"], 0.0)

    return df


def render_md_table(table_df: pd.DataFrame):
    cols = [str(c) for c in table_df.columns]
    header = "| " + " | ".join(cols) + " |"
    sep = "| " + " | ".join(["---"] * len(cols)) + " |"
    rows = []
    for row in table_df.itertuples(index=False):
        vals = [f"{v:,.2f}" if isinstance(v, float) else (f"{v:,}" if isinstance(v, int) else str(v)) for v in row]
        rows.append("| " + " | ".join(vals) + " |")
    st.markdown("\n".join([header, sep] + rows))


def compute_rule_kpis(sub_df: pd.DataFrame) -> pd.DataFrame:
    y_true = sub_df["is_fraud"].to_numpy()
    amts = sub_df["transaction_amount"].to_numpy()

    def eval_rule(y_pred, label):
        tp = int(((y_true == 1) & (y_pred == 1)).sum())
        fp = int(((y_true == 0) & (y_pred == 1)).sum())
        fn = int(((y_true == 1) & (y_pred == 0)).sum())
        flags = tp + fp
        precision = (tp / flags * 100) if flags else 0.0
        recall = (tp / (tp + fn) * 100) if (tp + fn) else 0.0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
        caught_amt = float(amts[(y_true == 1) & (y_pred == 1)].sum())
        return {
            "Rule / Strategy": label,
            "Total Flags": flags,
            "TP": tp,
            "FP": fp,
            "Precision %": round(precision, 2),
            "Recall %": round(recall, 2),
            "F1-Score %": round(f1, 2),
            "Fraud Loss Caught ($)": round(caught_amt, 2),
        }

    return pd.DataFrame(
        [
            eval_rule(sub_df["rule1_outlier"].to_numpy(), "R1_Outlier"),
            eval_rule(sub_df["rule2_midnight"].to_numpy(), "R2_Midnight"),
            eval_rule(sub_df["rule3_velocity"].to_numpy(), "R3_Velocity"),
            eval_rule(sub_df["rule4_geo_ato"].to_numpy(), "R4_Geo_ATO"),
            eval_rule(sub_df["is_flagged"].to_numpy(), "Combined Any-1"),
            eval_rule(sub_df["strict_flag"].to_numpy(), "Combined Strict-2"),
        ]
    )


# --- Header ---
st.title("🛡️ Credit Card Fraud Pattern Analysis Dashboard")
st.caption("Ashish Soni | ECE-2 | HCL Tech Data Analytics Project (120,000 Transactions Star Schema)")

df = load_and_score_data()

# --- Sidebar Filters ---
st.sidebar.header("Dashboard Filters")
all_phases = ["Baseline", "Seasonal_Shift", "ATO_Wave", "Post_Drift_Stabilization"]
selected_phases = st.sidebar.multiselect("Concept Drift Phases", all_phases, default=all_phases)

strategy = st.sidebar.radio(
    "Active Flagging Strategy",
    ["Any-1 (High Recall)", "Strict-2 (High Precision)"],
    index=0,
)

filtered_df = df[df["drift_phase_name"].isin(selected_phases)].copy()
if filtered_df.empty:
    st.warning("Kam se kam ek Concept Drift Phase select karo.")
    st.stop()

flag_col = "is_flagged" if "Any-1" in strategy else "strict_flag"

# --- Top KPI Cards ---
total_txns = len(filtered_df)
actual_frauds = int(filtered_df["is_fraud"].sum())
fraud_rate = (actual_frauds / total_txns * 100) if total_txns else 0.0
flagged_cnt = int(filtered_df[flag_col].sum())
tp_cnt = int(((filtered_df["is_fraud"] == 1) & (filtered_df[flag_col] == 1)).sum())
precision_val = (tp_cnt / flagged_cnt * 100) if flagged_cnt else 0.0
total_loss = filtered_df["fraud_amount_lost"].sum()
caught_loss = filtered_df.loc[(filtered_df["is_fraud"] == 1) & (filtered_df[flag_col] == 1), "transaction_amount"].sum()
caught_pct = (caught_loss / total_loss * 100) if total_loss else 0.0

c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Transactions", f"{total_txns:,}")
c2.metric("Actual Fraud Txns", f"{actual_frauds:,}", f"{fraud_rate:.2f}% Fraud Rate")
c3.metric("Flagged Alerts", f"{flagged_cnt:,}", f"{precision_val:.2f}% Precision")
c4.metric("Fraud Loss Caught", f"${caught_loss:,.2f}", f"{caught_pct:.2f}% of ${total_loss:,.0f}")

st.divider()

# --- Tabs ---
tab1, tab2, tab3, tab4 = st.tabs(
    ["📈 Drift Trends", "🎯 Rule Evaluation (R1–R4)", "🕒 Hourly & Merchant Audit", "🧪 Live Rule Tester"]
)

with tab1:
    st.subheader("Monthly Transaction Volume, Flagged Alerts & Fraud Rate")
    monthly = (
        filtered_df.groupby("txn_month", as_index=False)
        .agg(
            total_txns=("transaction_id", "count"),
            flagged_txns=(flag_col, "sum"),
            fraud_txns=("is_fraud", "sum"),
        )
        .sort_values("txn_month")
    )
    monthly["fraud_rate_pct"] = monthly["fraud_txns"] / monthly["total_txns"] * 100

    fig1, ax1 = plt.subplots(figsize=(10, 4))
    x = np.arange(len(monthly))
    ax1.bar(x - 0.18, monthly["total_txns"], width=0.36, color="#1d4ed8", alpha=0.85, label="Total Txns")
    ax1.bar(x + 0.18, monthly["flagged_txns"], width=0.36, color="#f59e0b", alpha=0.90, label=f"Flagged ({flag_col})")
    ax1.set_xticks(x)
    ax1.set_xticklabels(monthly["txn_month"], rotation=30, ha="right")
    ax1.set_ylabel("Transaction Count")
    ax1.grid(axis="y", linestyle="--", alpha=0.3)

    ax2 = ax1.twinx()
    ax2.plot(x, monthly["fraud_rate_pct"], color="#dc2626", marker="o", linewidth=2.2, label="Fraud Rate (%)")
    ax2.set_ylabel("Fraud Rate (%)", color="#dc2626")
    ax2.set_ylim(0, max(monthly["fraud_rate_pct"]) * 1.35)

    l1, lb1 = ax1.get_legend_handles_labels()
    l2, lb2 = ax2.get_legend_handles_labels()
    ax1.legend(l1 + l2, lb1 + lb2, loc="upper left")
    plt.tight_layout()
    st.pyplot(fig1)

    st.subheader("Executive Audit Summary by Drift Phase")
    phase_summary = (
        filtered_df.groupby("drift_phase_name", as_index=False)
        .agg(
            Total_Txns=("transaction_id", "count"),
            Actual_Frauds=("is_fraud", "sum"),
            Flagged_Txns=(flag_col, "sum"),
            Total_Fraud_Loss_USD=("fraud_amount_lost", "sum"),
        )
    )
    phase_summary["Fraud_Rate_%"] = (phase_summary["Actual_Frauds"] / phase_summary["Total_Txns"] * 100).round(2)
    phase_summary["Total_Fraud_Loss_USD"] = phase_summary["Total_Fraud_Loss_USD"].round(2)
    render_md_table(phase_summary)

with tab2:
    st.subheader("Rule-Level & Combined Detection KPIs")
    eval_df = compute_rule_kpis(filtered_df)
    render_md_table(eval_df)

    fig2, axes = plt.subplots(1, 2, figsize=(12, 4.3))
    y = np.arange(len(eval_df))
    axes[0].barh(y - 0.25, eval_df["Precision %"], height=0.25, color="#0f766e", label="Precision %")
    axes[0].barh(y, eval_df["Recall %"], height=0.25, color="#2563eb", label="Recall %")
    axes[0].barh(y + 0.25, eval_df["F1-Score %"], height=0.25, color="#ea580c", label="F1-Score %")
    axes[0].set_yticks(y)
    axes[0].set_yticklabels(eval_df["Rule / Strategy"], fontsize=8.5)
    axes[0].invert_yaxis()
    axes[0].set_xlim(0, 110)
    axes[0].set_title("Precision, Recall & F1-Score (%)")
    axes[0].legend(loc="lower right")
    axes[0].grid(axis="x", linestyle="--", alpha=0.35)

    indiv = eval_df.iloc[:4]
    axes[1].bar(
        indiv["Rule / Strategy"],
        indiv["Fraud Loss Caught ($)"],
        color=["#2563eb", "#f59e0b", "#0f766e", "#dc2626"],
    )
    axes[1].set_title("Fraud Loss Caught by Individual Rule ($)")
    axes[1].set_ylabel("USD ($)")
    axes[1].grid(axis="y", linestyle="--", alpha=0.35)
    plt.tight_layout()
    st.pyplot(fig2)

with tab3:
    col_left, col_right = st.columns(2)
    with col_left:
        st.subheader("Hourly Fraud Rate (Red = R2 Midnight Window)")
        hourly = (
            filtered_df.groupby("txn_hour", as_index=False)
            .agg(total_txns=("transaction_id", "count"), fraud_txns=("is_fraud", "sum"))
            .sort_values("txn_hour")
        )
        hourly["fraud_rate_pct"] = hourly["fraud_txns"] / hourly["total_txns"] * 100
        bar_colors = ["#dc2626" if (h == 23 or h <= 3) else "#3b82f6" for h in hourly["txn_hour"]]

        fig3, ax3 = plt.subplots(figsize=(6.5, 4))
        ax3.bar(hourly["txn_hour"], hourly["fraud_rate_pct"], color=bar_colors, alpha=0.88)
        ax3.set_xticks(range(0, 24, 2))
        ax3.set_xlabel("Hour of Day (00–23)")
        ax3.set_ylabel("Fraud Rate (%)")
        ax3.grid(axis="y", linestyle="--", alpha=0.35)
        plt.tight_layout()
        st.pyplot(fig3)

    with col_right:
        st.subheader("Merchant Category Fraud Exposure")
        merch_df = (
            filtered_df.groupby("merchant_category", as_index=False)
            .agg(
                Total_Txns=("transaction_id", "count"),
                Fraud_Txns=("is_fraud", "sum"),
                Fraud_Loss_USD=("fraud_amount_lost", "sum"),
            )
            .sort_values("Fraud_Loss_USD", ascending=False)
        )
        merch_df["Fraud_Rate_%"] = (merch_df["Fraud_Txns"] / merch_df["Total_Txns"] * 100).round(2)
        merch_df["Fraud_Loss_USD"] = merch_df["Fraud_Loss_USD"].round(2)
        render_md_table(merch_df)

with tab4:
    st.subheader("Interactive Single-Transaction Fraud Rule Scorer")
    col_a, col_b, col_c = st.columns(3)
    with col_a:
        amount = st.number_input("Transaction Amount ($)", min_value=1.0, value=295.0, step=10.0)
        cust_avg = st.number_input("Customer Avg Amount ($)", min_value=1.0, value=60.0, step=5.0)
        cust_std = st.number_input("Customer Std Dev ($)", min_value=1.0, value=20.0, step=2.0)
    with col_b:
        txn_hour = st.slider("Transaction Hour (0–23)", 0, 23, 1)
        gap_sec = st.number_input("Gap Since Prev Txn (sec)", min_value=0, value=140, step=10)
        txns_1h = st.number_input("Txns in Last 1 Hour", min_value=1, value=4, step=1)
    with col_c:
        geo_km = st.number_input("Geo Distance (km)", min_value=0.0, value=420.0, step=10.0)
        failed_auth = st.number_input("Failed Auth Attempts", min_value=0, value=3, step=1)

    zscore = (amount - cust_avg) / max(cust_std, 1.0)
    ratio = amount / max(cust_avg, 1.0)

    r1 = int((zscore > 3.0) or (ratio >= 3.5))
    r2 = int((txn_hour == 23) or (txn_hour <= 3))
    r3 = int((gap_sec <= 300) or (txns_1h >= 4))
    r4 = int((geo_km > 200) or (failed_auth >= 3))

    fired = []
    if r1:
        fired.append("R1_Outlier")
    if r2:
        fired.append("R2_Midnight")
    if r3:
        fired.append("R3_Velocity")
    if r4:
        fired.append("R4_Geo_ATO")

    count = r1 + r2 + r3 + r4
    st.markdown(f"**Computed Z-Score:** `{zscore:.2f}` | **Amount Ratio:** `{ratio:.2f}x` | **Triggered Rules:** `{', '.join(fired) if fired else 'None'}`")

    if count >= 2:
        st.error(f"🚨 BLOCK & STEP-UP AUTH — Strict-2 High Confidence Alert ({count} rules fired)")
    elif count == 1:
        st.warning(f"⚠️ FLAG FOR REVIEW / OTP CHALLENGE — Any-1 Alert ({fired[0]})")
    else:
        st.success("✅ APPROVE — Clean Transaction (0 rules fired)")