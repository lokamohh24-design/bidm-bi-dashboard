"""Executive BI Dashboard - Superstore Sales (Streamlit + Plotly)."""

from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

st.set_page_config(page_title="Superstore Executive BI Dashboard", page_icon="📊", layout="wide")

_here = Path(__file__).parent
DATA_PATH = _here / "data" / "superstore.csv"
if not DATA_PATH.exists():
    DATA_PATH = _here / "superstore.csv"
TARGETS = {"revenue": 3_500_000, "margin": 12.0, "aov": 2_500, "discount": 5.0, "delivery": 2.5}


@st.cache_data(show_spinner=False)
def load_data() -> pd.DataFrame:
    df = pd.read_csv(DATA_PATH, parse_dates=["order_date", "ship_date"])
    df["delivery_days"] = (df["ship_date"] - df["order_date"]).dt.days
    df["month"] = df["order_date"].dt.to_period("M").dt.to_timestamp()
    df["quarter"] = df["order_date"].dt.to_period("Q").dt.to_timestamp()
    df["year"] = df["order_date"].dt.to_period("Y").dt.to_timestamp()
    return df


df = load_data()
max_d = df["order_date"].max()

# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.header("🎛️ Filters")
    st.caption("Slice and dice the data cube live.")
    period = st.selectbox("Period", ["Last 12 months", "Last 24 months", "All time"])
    regions = st.multiselect("Region", sorted(df["region"].unique()), default=sorted(df["region"].unique()))
    cats = st.multiselect("Product category", sorted(df["category"].unique()), default=sorted(df["category"].unique()))
    modes = st.multiselect("Ship mode", sorted(df["ship_mode"].unique()), default=sorted(df["ship_mode"].unique()))
    segs = st.multiselect("Customer segment", sorted(df["segment"].unique()), default=sorted(df["segment"].unique()))
    disc_max = float(df["discount"].max() * 100)
    disc_rng = st.slider("Discount (%)", 0.0, disc_max, (0.0, disc_max))

months = {"Last 12 months": 12, "Last 24 months": 24}.get(period)
start = max_d - pd.DateOffset(months=months) if months else df["order_date"].min()
span = max_d - start


def pick(frame, lo, hi):
    m = (frame["order_date"] > lo) & (frame["order_date"] <= hi)
    m &= frame["region"].isin(regions) & frame["category"].isin(cats)
    m &= frame["ship_mode"].isin(modes) & frame["segment"].isin(segs)
    m &= frame["discount"].mul(100).between(*disc_rng)
    return frame[m]


cur = pick(df, start, max_d)
prev = pick(df, start - span, start)

if cur.empty:
    st.warning("No orders match these filters. Widen the period or add a region, category or ship mode back.")
    st.stop()


def kpis(f):
    rev = f["sales"].sum()
    orders = f["order_id"].nunique()
    return {
        "revenue": rev,
        "margin": f["profit"].sum() / rev * 100 if rev else 0,
        "orders": orders,
        "aov": rev / orders if orders else 0,
        "discount": f["discount"].mean() * 100 if len(f) else 0,
        "delivery": f["delivery_days"].mean() if len(f) else 0,
    }


k, p = kpis(cur), kpis(prev)


def delta(key, pct=True):
    if not p["revenue"]:
        return None
    if pct:
        return f"{(k[key] - p[key]) / abs(p[key]) * 100:+.1f}%" if p[key] else None
    return f"{k[key] - p[key]:+.2f}"


st.title("📊 Superstore Executive BI Dashboard")
st.caption(f"Showing {start:%d %b %Y} to {max_d:%d %b %Y} · {cur['order_id'].nunique():,} orders. Deltas compare with the previous period of the same length.")

c = st.columns(5)
c[0].metric("Total revenue", f"{k['revenue']:,.0f}", delta("revenue"))
c[0].caption(f"🎯 Target ≥ {TARGETS['revenue']:,} · " + ("✅ met" if k["revenue"] >= TARGETS["revenue"] else "⚠️ below"))
c[1].metric("Profit margin", f"{k['margin']:.1f}%", delta("margin", False) + " pts" if delta("margin", False) else None)
c[1].caption(f"🎯 Target ≥ {TARGETS['margin']}% · " + ("✅ met" if k["margin"] >= TARGETS["margin"] else "⚠️ below"))
c[2].metric("Avg order value", f"{k['aov']:,.0f}", delta("aov"))
c[2].caption(f"🎯 Target ≥ {TARGETS['aov']:,} · " + ("✅ met" if k["aov"] >= TARGETS["aov"] else "⚠️ below"))
c[3].metric("Avg discount", f"{k['discount']:.1f}%", delta("discount", False), delta_color="inverse")
c[3].caption(f"🎯 Target ≤ {TARGETS['discount']}% · " + ("✅ met" if k["discount"] <= TARGETS["discount"] else "⚠️ above"))
c[4].metric("Avg delivery (days)", f"{k['delivery']:.1f}", delta("delivery", False), delta_color="inverse")
c[4].caption(f"🎯 Target ≤ {TARGETS['delivery']} · " + ("✅ met" if k["delivery"] <= TARGETS["delivery"] else "⚠️ above"))

# ----------------------------------------------------------------- insights
st.subheader("💡 Automated insights")
cat_rev = cur.groupby("category")["sales"].sum().sort_values(ascending=False)
reg_rev = cur.groupby("region")["sales"].sum().sort_values(ascending=False)
mon = cur.groupby("month")["sales"].sum()
sub_p = cur.groupby("sub_category")["profit"].sum().sort_values()
st.info(f"**{cat_rev.index[0]}** is the leading category with {cat_rev.iloc[0] / cat_rev.sum() * 100:.1f}% of revenue; **{cat_rev.index[-1]}** is the weakest ({cat_rev.iloc[-1] / cat_rev.sum() * 100:.1f}%).")
st.info(f"**{reg_rev.index[0]}** is the strongest region ({reg_rev.iloc[0] / reg_rev.sum() * 100:.1f}% of revenue).")
st.info(f"Best month: {mon.idxmax():%b %Y} ({mon.max():,.0f}); weakest: {mon.idxmin():%b %Y} ({mon.min():,.0f}).")
if sub_p.iloc[0] < 0:
    st.error(f"ALERT: **{sub_p.index[0]}** is losing money ({sub_p.iloc[0]:,.0f} profit). {(cur.groupby('sub_category')['profit'].sum() < 0).sum()} sub-categories are unprofitable in this selection.")
if k["margin"] < TARGETS["margin"]:
    st.error(f"ALERT: profit margin is {k['margin']:.1f}%, {TARGETS['margin'] - k['margin']:.1f} pts below the {TARGETS['margin']}% target.")

tab1, tab2, tab3 = st.tabs(["📈 Overview", "🔎 Drill-down", "🗂️ Data & export"])

# ----------------------------------------------------------------- overview
with tab1:
    left, right = st.columns(2)
    with left:
        by_cat = cur.groupby("category", as_index=False).agg(Revenue=("sales", "sum"), Profit=("profit", "sum"))
        by_cat["Margin %"] = by_cat["Profit"] / by_cat["Revenue"] * 100
        f1 = px.bar(by_cat.sort_values("Revenue"), x="Revenue", y="category", orientation="h", color="Margin %",
                    color_continuous_scale="Tealgrn", text_auto=".3s", title="Revenue by category (colour = margin %)")
        st.plotly_chart(f1, width="stretch")
    with right:
        grain = st.radio("Time grain", ["Month", "Quarter", "Year"], horizontal=True)
        col = grain.lower()
        t = cur.groupby(col, as_index=False).agg(Revenue=("sales", "sum"), Profit=("profit", "sum"), Disc=("discount", "mean"))
        t["Disc"] *= 100
        f2 = make_subplots(specs=[[{"secondary_y": True}]])
        f2.add_trace(go.Bar(x=t[col], y=t["Revenue"], name="Revenue", marker_color="#3B82F6"), secondary_y=False)
        f2.add_trace(go.Scatter(x=t[col], y=t["Disc"], name="Avg discount %", mode="lines+markers", line=dict(color="#10B981", width=3)), secondary_y=True)
        f2.update_layout(title=f"Revenue and average discount by {grain.lower()}", hovermode="x unified", legend=dict(orientation="h", y=1.12))
        f2.update_yaxes(title_text="Revenue", secondary_y=False)
        f2.update_yaxes(title_text="Avg discount %", ticksuffix="%", secondary_y=True)
        st.plotly_chart(f2, width="stretch")

    st.subheader("🏆 Regional scorecard")
    sc = cur.groupby("region").agg(Revenue=("sales", "sum"), Profit=("profit", "sum"), Orders=("order_id", "nunique"),
                                   Discount=("discount", "mean"), Delivery=("delivery_days", "mean")).reset_index()
    sc["Margin %"] = sc["Profit"] / sc["Revenue"] * 100
    sc["Discount"] *= 100
    sc = sc.sort_values("Revenue", ascending=False)
    st.dataframe(
        sc.style.format({"Revenue": "{:,.0f}", "Profit": "{:,.0f}", "Margin %": "{:.1f}%", "Discount": "{:.1f}%", "Delivery": "{:.1f}"})
        .background_gradient(subset=["Revenue", "Margin %"], cmap="Greens"),
        width="stretch", hide_index=True,
    )

# --------------------------------------------------------------- drill-down
with tab2:
    a, b = st.columns(2)
    with a:
        sp = cur.groupby(["sub_category", "category"], as_index=False).agg(
            Revenue=("sales", "sum"), Delivery=("delivery_days", "mean"), Disc=("discount", "mean"), Profit=("profit", "sum"))
        sp["Margin %"] = sp["Profit"] / sp["Revenue"] * 100
        sp["Disc"] *= 100
        f3 = px.scatter(sp, x="Disc", y="Margin %", size="Revenue", color="category", hover_name="sub_category",
                        size_max=50, title="Discount vs margin (bubble = revenue)")
        if len(sp) > 2:
            m, c0 = np.polyfit(sp["Disc"], sp["Margin %"], 1)
            xs = np.linspace(sp["Disc"].min(), sp["Disc"].max(), 20)
            f3.add_trace(go.Scatter(x=xs, y=m * xs + c0, mode="lines", name="OLS trend", line=dict(dash="dash", color="orange")))
        f3.add_hline(y=0, line_dash="dot", line_color="#94A3B8")
        f3.update_layout(xaxis_title="Avg discount %")
        st.plotly_chart(f3, width="stretch")
    with b:
        sb = cur.groupby(["region", "category", "ship_mode"], as_index=False)["sales"].sum().rename(columns={"sales": "revenue"})
        f4 = px.sunburst(sb, path=["region", "category", "ship_mode"], values="revenue", color="revenue",
                         color_continuous_scale="Tealgrn", title="Drill-down: region > category > ship mode")
        st.plotly_chart(f4, width="stretch")

# ------------------------------------------------------------------- export
with tab3:
    st.caption(f"{len(cur):,} filtered rows")
    st.dataframe(cur.drop(columns=["month", "quarter", "year"]).head(500), width="stretch", hide_index=True)
    st.download_button("⬇️ Download filtered data (CSV)",
                       cur.drop(columns=["month", "quarter", "year"]).to_csv(index=False).encode("utf-8"),
                       "filtered_superstore.csv", "text/csv")
