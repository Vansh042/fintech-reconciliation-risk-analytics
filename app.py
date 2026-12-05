from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(
    page_title="FinTech Reconciliation & Credit Risk Dashboard",
    layout="wide",
)

DATA_DIR = Path(__file__).resolve().parent / "data" / "processed"


@st.cache_data
def load_data():
    recon_detail = pd.read_csv(DATA_DIR / "vw_reconciliation_detail.csv")
    loan_dpd = pd.read_csv(DATA_DIR / "vw_loan_dpd_status.csv")
    return recon_detail, loan_dpd


recon_df, loans_df = load_data()

# --- Header ---
st.title("FinTech Payment Reconciliation & Credit Risk Dashboard")
st.caption("As-of Date: 2026-11-30 | Source: 5-Table SQLite Analytics Layer")

# --- Sidebar Filters ---
st.sidebar.header("Portfolio Filters")

selected_bands = st.sidebar.multiselect(
    "Credit Score Band",
    options=sorted(loans_df["credit_score_band"].unique()),
    default=sorted(loans_df["credit_score_band"].unique()),
)
selected_channels = st.sidebar.multiselect(
    "Acquisition Channel",
    options=sorted(loans_df["acquisition_channel"].unique()),
    default=sorted(loans_df["acquisition_channel"].unique()),
)
selected_tiers = st.sidebar.multiselect(
    "City Tier",
    options=sorted(loans_df["city_tier"].unique()),
    default=sorted(loans_df["city_tier"].unique()),
)

st.sidebar.divider()
st.sidebar.header("Reconciliation Filters")

selected_modes = st.sidebar.multiselect(
    "Payment Mode",
    options=sorted(recon_df["payment_mode"].unique()),
    default=sorted(recon_df["payment_mode"].unique()),
)

# Apply filters
f_loans = loans_df[
    loans_df["credit_score_band"].isin(selected_bands)
    & loans_df["acquisition_channel"].isin(selected_channels)
    & loans_df["city_tier"].isin(selected_tiers)
]
f_recon = recon_df[recon_df["payment_mode"].isin(selected_modes)]

# --- Top KPI Row ---
total_loans = len(f_loans)
total_outstanding = f_loans["outstanding_balance"].sum()
par30_exposure = f_loans.loc[f_loans["max_dpd"] > 30, "outstanding_balance"].sum()
par30_pct = (par30_exposure / total_outstanding * 100) if total_outstanding > 0 else 0.0

total_txns = len(f_recon)
matched_txns = (f_recon["recon_status"] == "MATCHED").sum()
match_rate = (matched_txns / total_txns * 100) if total_txns > 0 else 0.0
abs_variance = f_recon["gross_variance"].abs().sum()

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Total Loans", f"{total_loans:,}")
k2.metric("Outstanding Portfolio", f"₹{total_outstanding / 1e7:.2f} Cr")
k3.metric("PAR 30 (%)", f"{par30_pct:.2f}%")
k4.metric("Recon Match Rate", f"{match_rate:.2f}%")
k5.metric("Unreconciled Variance", f"₹{abs_variance / 1e5:.2f} L")

st.divider()

# --- Tabs ---
tab1, tab2 = st.tabs(["Payment Reconciliation Audit", "Credit Risk & Delinquency (DPD / PAR)"])

with tab1:
    recon_summary = (
        f_recon.groupby("recon_status", as_index=False)
        .agg(
            txn_count=("txn_id", "count"),
            ledger_amount=("ledger_amount", "sum"),
            settled_gross=("settled_gross_amount", "sum"),
            abs_variance=("gross_variance", lambda s: s.abs().sum()),
            avg_lag_days=("settlement_lag_days", "mean"),
        )
        .sort_values("txn_count", ascending=False)
    )

    c1, c2 = st.columns(2)
    with c1:
        fig_status = px.bar(
            recon_summary,
            x="recon_status",
            y="txn_count",
            color="recon_status",
            text_auto=True,
            title="Transaction Volume by Reconciliation Status",
        )
        fig_status.update_layout(showlegend=False, xaxis_title="", yaxis_title="Transactions")
        st.plotly_chart(fig_status, width="stretch")

    with c2:
        exceptions_only = f_recon[f_recon["recon_status"] != "MATCHED"].copy()
        var_by_status = (
            exceptions_only.groupby("recon_status", as_index=False)["gross_variance"]
            .apply(lambda s: s.abs().sum())
            .rename(columns={"gross_variance": "abs_variance"})
            .sort_values("abs_variance", ascending=False)
        )
        fig_var = px.bar(
            var_by_status,
            x="recon_status",
            y="abs_variance",
            color="recon_status",
            title="Unreconciled Variance by Exception Type (₹)",
        )
        fig_var.update_layout(showlegend=False, xaxis_title="", yaxis_title="Absolute Variance (₹)")
        st.plotly_chart(fig_var, width="stretch")

    st.subheader(f"Actionable Exception Log ({len(exceptions_only):,} records)")
    status_filter = st.multiselect(
        "Filter Exception Types",
        options=sorted(exceptions_only["recon_status"].unique()),
        default=sorted(exceptions_only["recon_status"].unique()),
    )
    filtered_exc = exceptions_only[exceptions_only["recon_status"].isin(status_filter)]
    st.dataframe(filtered_exc, width="stretch", hide_index=True)

    st.download_button(
        label="Download Filtered Exceptions (CSV)",
        data=filtered_exc.to_csv(index=False).encode("utf-8"),
        file_name="reconciliation_exceptions.csv",
        mime="text/csv",
    )

with tab2:
    dpd_summary = (
        f_loans.groupby("dpd_bucket", as_index=False)
        .agg(
            loan_count=("loan_id", "count"),
            total_outstanding=("outstanding_balance", "sum"),
            total_overdue=("overdue_amount", "sum"),
        )
        .sort_values("dpd_bucket")
    )

    seg_summary = (
        f_loans.groupby(["credit_score_band", "acquisition_channel"], as_index=False)
        .agg(
            total_loans=("loan_id", "count"),
            total_outstanding=("outstanding_balance", "sum"),
            par30_exposure=("outstanding_balance", lambda s: s[f_loans.loc[s.index, "max_dpd"] > 30].sum()),
        )
    )
    seg_summary["par30_pct"] = (
        seg_summary["par30_exposure"] / seg_summary["total_outstanding"] * 100
    ).fillna(0).round(2)

    c3, c4 = st.columns(2)
    with c3:
        fig_dpd = px.bar(
            dpd_summary,
            x="dpd_bucket",
            y="total_outstanding",
            color="dpd_bucket",
            title="Outstanding Portfolio by DPD Bucket (₹)",
        )
        fig_dpd.update_layout(showlegend=False, xaxis_title="", yaxis_title="Outstanding Balance (₹)")
        st.plotly_chart(fig_dpd, width="stretch")

    with c4:
        fig_par = px.bar(
            seg_summary.sort_values("par30_pct", ascending=False),
            x="acquisition_channel",
            y="par30_pct",
            color="credit_score_band",
            barmode="group",
            title="PAR 30 (%) by Acquisition Channel & Credit Band",
        )
        fig_par.update_layout(xaxis_title="", yaxis_title="PAR 30 (%)")
        st.plotly_chart(fig_par, width="stretch")

    st.subheader("Segment Risk Breakdown")
    st.dataframe(
        seg_summary.sort_values("par30_pct", ascending=False),
        width="stretch",
        hide_index=True,
    )
