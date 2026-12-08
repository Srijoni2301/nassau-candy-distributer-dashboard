"""
Nassau Candy Distributor
Product Line Profitability and Margin Performance Dashboard

Run with:  streamlit run app.py

"""
import os
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import data_quality as dq

# ---------------------------------------------------------------- settings
DATA_NAME = "Nassau Candy Distributor - Cleaned.csv"
HIGH_SALES = 0.05      # Day 2: high sales = 5% or more of revenue
HIGH_MARGIN = 0.60     # Day 2: high margin = 60% or more
RISK = 0.25            # Day 4: over-dependency if one item brings more than 25%
DIV_ORDER = ["Chocolate", "Sugar", "Other"]
ACTION_ORDER = ["Discontinuation review", "Repricing review", "Repricing review (low priority)",
                "Cost renegotiation", "Keep and protect"]
ACTION_COLORS = {"Discontinuation review": "#c0392b", "Repricing review": "#e67e22",
                 "Repricing review (low priority)": "#f4d03f", "Cost renegotiation": "#2e86c1",
                 "Keep and protect": "#27ae60"}
DIV_COLORS = {"Chocolate": "#7b4a2d", "Sugar": "#e377c2", "Other": "#17becf"}
OK, BELOW, GREY = "#2e86c1", "#c0392b", "#95a5a6"
RED_ROW = "background-color:#f5b7b1"
CHART_FONT = dict(size=13)

st.set_page_config(page_title="Nassau Candy Profitability Dashboard", layout="wide")


# ---------------------------------------------------------------- small helpers
def money(x):
    return f"${x:,.2f}"


def short(x, prefix=""):
    """Short form for the KPI cards, like $141.8K or 1.2M. The exact number goes in the hover help."""
    for size, unit in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(x) >= size:
            return f"{prefix}{x / size:.1f}{unit}"
    return f"{prefix}{x:,.0f}"


def pct(x, dp=1):
    return f"{x * 100:.{dp}f}%"


def plural(n, word):
    return f"{n:,} {word}" + ("" if n == 1 else "s")


def note(text):
    st.caption("**What this shows:** " + text)


def table(df, styler=None, widths=None, fmt=None):
    """Show a whole table. Long text wraps inside its cell so nothing is cut off."""
    obj = df.style if styler is None else styler
    if fmt:
        obj = obj.format(fmt, na_rep="")
    obj = obj.hide(axis="index").set_table_styles([
        {"selector": "th", "props": "text-align:left; font-weight:600; background-color:#f4f6f7;"},
        {"selector": "td", "props": "vertical-align:top;"}])
    st.table(obj)


def style_fig(fig, height):
    fig.update_layout(height=height, font=CHART_FONT, hoverlabel=dict(font_size=13),
                      margin=dict(t=30, b=10, l=10, r=10), plot_bgcolor="white")
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="#eeeeee")
    return fig


# ---------------------------------------------------------------- data
def find_data():
    here = Path(__file__).resolve().parent
    override = os.environ.get("NASSAU_DATA_FILE")   # used by the test script to load other files
    if override and Path(override).exists():
        return Path(override)
    for p in (here / DATA_NAME, here / "data" / DATA_NAME, here.parent / DATA_NAME):
        if p.exists():
            return p
    return None


@st.cache_data(show_spinner="Checking the data...")
def load(file_bytes):
    raw = dq.read_raw(file_bytes)
    cleaned, rep = dq.clean(raw)
    return raw, cleaned, rep


# The sidebar shows Filters first and the data source below, so we reserve the top spot now.
filter_box = st.sidebar.container()
st.sidebar.divider()
st.sidebar.header("Data source")
upload = st.sidebar.file_uploader("Upload a data file (optional)", type=["csv"],
                                  help="Leave empty to use the cleaned project file. You can upload the raw file too.")
if upload is not None:
    file_bytes, source_name = upload.getvalue(), upload.name
else:
    path = find_data()
    if path is None:
        st.error(f"Could not find '{DATA_NAME}'. Put it next to app.py or in the folder above it, or upload a file.")
        st.stop()
    file_bytes, source_name = path.read_bytes(), path.name
try:
    raw, cleaned, rep = load(file_bytes)
except Exception as err:  # not a readable CSV at all
    st.error(f"Could not read '{source_name}' as a CSV file ({err}). Please upload the Nassau Candy Distributor CSV.")
    st.stop()

with st.sidebar.expander("Data Quality", expanded=True):
    st.caption(f"Checked and cleaned in memory every time a file is loaded. Source: {source_name}")
    if not rep["ok"]:
        st.error("Missing columns: " + ", ".join(rep["missing_columns"]))
    else:
        st.metric("Rows loaded", f"{rep['rows_before']:,}")
        st.metric("Rows auto-fixed", f"{rep['rows_fixed']:,}")
        dropped = rep["cols_before"] - rep["cols_after"]
        st.metric("Columns (none dropped)" if dropped == 0 else "Columns", f"{rep['cols_after']}")
        st.metric("Checks passed or fixed", f"{rep['checks_passed']} of {len(rep['checks'])}")
        st.markdown("**Changes made:**")
        made = rep["changes"][~rep["changes"].After.eq("Left blank") & rep["changes"]["Rows changed"].gt(0)]
        st.markdown("\n".join(f"- {w} ({plural(int(n), 'row')})" for w, n in zip(made.What, made["Rows changed"]))
                    if len(made) else "- None. The file was already clean.")
        bad = rep["checks"][rep["checks"].Result != "Pass"]
        if len(bad):
            st.markdown("**Checks that need a look:**")
            st.markdown("\n".join(f"- {c} ({r}): {d}" for c, r, d in zip(bad.Check, bad.Result, bad.Detail)))
        st.markdown("**Flagged items (kept, not removed):**")
        st.markdown("\n".join(f"- {f} ({plural(int(r), 'row')})" for f, r in zip(rep["flags"].Flag, rep["flags"].Rows)))
        st.caption("Gross Margin % is worked out fresh everywhere as Gross Profit / Sales.")
        stem = Path(source_name).stem.replace(" - Cleaned", "")
        st.download_button("Download cleaned CSV", cleaned.to_csv(index=False).encode("utf-8"),
                           file_name=f"{stem} - Cleaned.csv", mime="text/csv", width="stretch")
        st.download_button("Download change log", rep["change_log"].to_csv(index=False).encode("utf-8"),
                           file_name=f"{stem} - Change Log.csv", mime="text/csv", width="stretch",
                           help="Every changed cell, with its line in the file, the value before and the value after.")

if not rep["ok"]:
    st.error("This file is missing columns the dashboard needs: " + ", ".join(rep["missing_columns"])
             + ". Please upload the Nassau Candy Distributor file.")
    st.stop()
data = dq.to_analysis(cleaned)
if data["Order Date"].notna().sum() == 0:
    st.error("No order date in this file could be read, so the dashboard cannot be shown. See the Data Quality panel on the left.")
    st.stop()
DIVS = [x for x in DIV_ORDER if x in set(data["Division"])] + sorted(set(data["Division"]) - set(DIV_ORDER))
for x in DIVS:
    DIV_COLORS.setdefault(x, GREY)


# ---------------------------------------------------------------- analysis helpers
def product_table(d):
    """One row per product with the Day 2 and Day 4 measures, worked out on the filtered data."""
    ts, tp = d["Sales"].sum(), d["Gross Profit"].sum()
    cm = tp / ts if ts else 0
    p = (d.groupby(["Division", "Product Name"])
         .agg(Units=("Units", "sum"), Sales=("Sales", "sum"), Cost=("Cost", "sum"), GP=("Gross Profit", "sum"))
         .reset_index())
    p["Margin"] = p.GP / p.Sales
    p["ProfitPerUnit"] = p.GP / p.Units
    p["RevShare"] = p.Sales / ts
    p["ProfShare"] = p.GP / tp
    p["CostRatio"] = p.Cost / p.Sales
    price, ucost = p.Sales / p.Units, p.Cost / p.Units
    p["PriceGap"] = np.maximum(ucost / (1 - cm) / price - 1, 0) if cm < 1 else 0

    def group(x):
        if x.RevShare >= HIGH_SALES and x.Margin >= HIGH_MARGIN:
            return "High profit / high margin"
        if x.RevShare >= HIGH_SALES:
            return "High sales / low margin"
        return "Low sales / low profit"

    def action(x):
        m, rs = x.Margin, x.RevShare
        if m < 0.20 and rs < 0.01:
            return "Discontinuation review", f"Margin is only {pct(m)} and it brings just {pct(rs, 2)} of revenue."
        if m < 0.60 and rs >= 0.01:
            return "Repricing review", (f"Margin is {pct(m)}, below 60%, and it is a real seller ({pct(rs)} of revenue). "
                                        f"A price rise of about {x.PriceGap * 100:.0f}% would reach the company margin.")
        if m < 0.60:
            return "Repricing review (low priority)", f"Margin is {pct(m)}, below 60%, but it brings only {pct(rs, 2)} of revenue."
        if m < cm:
            return "Cost renegotiation", f"Margin is {pct(m)}, below the company margin of {pct(cm)}. Cost is {pct(x.CostRatio)} of sales."
        return "Keep and protect", f"Margin is {pct(m)}, at or above the company margin."

    if len(p):
        p["Group"] = p.apply(group, axis=1)
        p[["Action", "Reason"]] = p.apply(lambda x: pd.Series(action(x)), axis=1)
    else:
        p["Group"], p["Action"], p["Reason"] = [], [], []
    return p.sort_values("GP", ascending=False).reset_index(drop=True), cm


def pareto(d, key, val):
    t = d.groupby(key)[val].sum().sort_values(ascending=False).reset_index()
    t.columns = ["Name", "Value"]
    t["Share"] = t.Value / t.Value.sum()
    t["Cum"] = t.Share.cumsum()
    t["In80"] = t.Cum.shift(1).fillna(0) < 0.8
    return t


def pareto_chart(t, color, label):
    fig = go.Figure()
    fig.add_bar(x=t.Name, y=t.Share * 100, name=f"Share of {label} %",
                marker_color=[color if v else "#c9d6df" for v in t.In80],
                hovertemplate="%{x}<br>Share: %{y:.1f}%<extra></extra>")
    fig.add_scatter(x=t.Name, y=t.Cum * 100, name="Cumulative %", mode="lines+markers", yaxis="y2",
                    line=dict(color="#333"), hovertemplate="%{x}<br>Cumulative: %{y:.1f}%<extra></extra>")
    fig.add_hline(y=80, line_dash="dash", line_color=BELOW, yref="y2",
                  annotation_text="80% line", annotation_position="bottom right")
    style_fig(fig, 540)
    fig.update_layout(yaxis=dict(title=f"Share of total {label} %", rangemode="tozero"),
                      yaxis2=dict(title="Cumulative %", overlaying="y", side="right", range=[0, 105],
                                  tickmode="linear", dtick=20, showgrid=False),
                      legend=dict(orientation="h", y=1.08, x=0), xaxis=dict(tickangle=-45, automargin=True))
    return fig


# ---------------------------------------------------------------- sidebar filters
dmin, dmax = data["Order Date"].min().date(), data["Order Date"].max().date()
DEFAULTS = {"f_dates": (dmin, dmax), "f_divs": DIVS, "f_thr": int(HIGH_MARGIN * 100), "f_search": ""}
if st.session_state.get("f_source") != source_name + str(len(file_bytes)):
    st.session_state.update(DEFAULTS, f_source=source_name + str(len(file_bytes)))


def reset_filters():
    st.session_state.update(DEFAULTS)


with filter_box:
    st.header("Filters")
    dr = st.date_input("Date range (by Order Date)", min_value=dmin, max_value=dmax, format="DD-MM-YYYY", key="f_dates")
    if isinstance(dr, (list, tuple)):
        start, end = (dr[0], dr[1]) if len(dr) == 2 else (dr[0], dr[0]) if len(dr) == 1 else (dmin, dmax)
    else:
        start = end = dr
    divs = st.multiselect("Division", DIVS, key="f_divs", placeholder="Pick at least one division")
    threshold = st.slider("Margin threshold (%)", 0, 100, step=1, key="f_thr",
                          help="Products below this margin are marked in red. They are not hidden.") / 100
    search = st.text_input("Product search", key="f_search", placeholder="Type part of a product name")
    st.button("Reset filters", on_click=reset_filters, width="stretch")

mask = data["Order Date"].dt.date.between(start, end) & data["Division"].isin(divs)
if search.strip():
    mask &= data["Product Name"].str.contains(search.strip(), case=False, regex=False)
df = data[mask]

# ---------------------------------------------------------------- header + KPI cards
st.title("Nassau Candy Distributor: Product Line Profitability")
div_txt = "all divisions" if set(divs) == set(DIVS) else ("no division" if not divs else ", ".join(divs) + " only")
srch_txt = f', products matching "{search.strip()}"' if search.strip() else ""
st.info(f"Showing orders from **{start:%d-%m-%Y}** to **{end:%d-%m-%Y}**, **{div_txt}**{srch_txt}. "
        f"Margin threshold **{pct(threshold, 0)}**: products below it are marked in red, never hidden.")

kpi = st.container()
tab1, tab2, tab3, tab4 = st.tabs(["Product Profitability Overview", "Division Performance",
                                  "Cost vs Margin Diagnostics", "Profit Concentration"])

if df.empty:
    msg = ("No division is selected. Pick at least one division on the left." if not divs else
           "No orders match these filters. Try a wider date range, another division or a different search.")
    for t in (tab1, tab2, tab3, tab4):
        t.warning(msg)
    st.stop()

prod, cm = product_table(df)
prod["Below"] = prod.Margin < threshold
TS, TP = df["Sales"].sum(), df["Gross Profit"].sum()

k1, k2, k3, k4 = kpi.columns(4)
k1.metric("Total Sales", short(TS, "$"), help=f"Exact: {money(TS)}")
k2.metric("Gross Profit", short(TP, "$"), help=f"Exact: {money(TP)}")
k3.metric("Gross Margin %", pct(cm), help=f"Exact: {cm * 100:.4f}% (Gross Profit / Sales)")
k4.metric("Units Sold", short(df["Units"].sum()), help=f"Exact: {int(df['Units'].sum()):,} units")

# ---------------------------------------------------------------- Tab 1: products
with tab1:
    nb = int(prod.Below.sum())
    st.markdown(f"**{nb} of {plural(len(prod), 'product')}** {'is' if nb == 1 else 'are'} below the "
                f"{pct(threshold, 0)} margin threshold (shown in red).")
    st.subheader("Margin leaderboard")
    lb = prod.sort_values("Margin", ascending=False).reset_index(drop=True)
    show = pd.DataFrame({
        "Rank": range(1, len(lb) + 1), "Product": lb["Product Name"], "Division": lb.Division,
        "Gross Margin %": lb.Margin * 100, "Gross Profit ($)": lb.GP, "Sales ($)": lb.Sales,
        "Profit per Unit ($)": lb.ProfitPerUnit, "Share of Profit %": lb.ProfShare * 100, "Group": lb.Group,
    })
    below = lb.Below.values
    table(show, show.style.apply(lambda r: [RED_ROW if below[r.name] else "" for _ in r], axis=1),
          widths={"Rank": "small", "Product": "large", "Group": "medium"},
          fmt={"Gross Margin %": "{:.1f}", "Gross Profit ($)": "{:,.2f}", "Sales ($)": "{:,.2f}",
               "Profit per Unit ($)": "{:,.2f}", "Share of Profit %": "{:.2f}"})
    note("every product ranked from the highest gross margin to the lowest. Groups use the Day 2 rules: "
         "high sales means 5% or more of revenue, high margin means 60% or more.")

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Profit contribution by product")
        pc = prod.sort_values("GP")
        fig = go.Figure(go.Bar(x=pc.ProfShare * 100, y=pc["Product Name"], orientation="h",
                               marker_color=[BELOW if b else OK for b in pc.Below],
                               text=[f"{v * 100:.1f}%" for v in pc.ProfShare], textposition="outside",
                               customdata=np.c_[pc.GP, pc.Margin * 100],
                               hovertemplate="%{y}<br>Share of profit: %{x:.2f}%<br>Profit: $%{customdata[0]:,.2f}"
                                             "<br>Margin: %{customdata[1]:.1f}%<extra></extra>"))
        style_fig(fig, 540).update_layout(xaxis=dict(title="Share of total gross profit %",
                                                     range=[0, max(pc.ProfShare.max(), 0.01) * 118]))
        st.plotly_chart(fig, width="stretch")
        note("how much of the total profit each product brings. Red bars are below the margin threshold.")
    with c2:
        st.subheader("Revenue share vs profit share")
        rs = prod.sort_values("Sales")
        fig = go.Figure()
        fig.add_bar(y=rs["Product Name"], x=rs.RevShare * 100, name="Share of revenue %", orientation="h",
                    marker_color=GREY, hovertemplate="%{y}<br>Share of revenue: %{x:.2f}%<extra></extra>")
        fig.add_bar(y=rs["Product Name"], x=rs.ProfShare * 100, name="Share of profit % (red if below threshold)",
                    orientation="h", marker_color=[BELOW if b else OK for b in rs.Below],
                    hovertemplate="%{y}<br>Share of profit: %{x:.2f}%<extra></extra>")
        style_fig(fig, 540).update_layout(barmode="group", xaxis_title="% of total", margin=dict(t=10, b=80),
                                          legend=dict(orientation="h", y=-0.12, x=0))
        st.plotly_chart(fig, width="stretch")
        note("if a product's profit bar is shorter than its revenue bar, it earns less than its fair share of profit.")

# ---------------------------------------------------------------- Tab 2: divisions
with tab2:
    dv = (df.groupby("Division").agg(Sales=("Sales", "sum"), GP=("Gross Profit", "sum"))
          .reindex([x for x in DIVS if x in set(df.Division)]).reset_index())
    dv["Margin"] = dv.GP / dv.Sales
    dv["RevShare"], dv["ProfShare"] = dv.Sales / TS, dv.GP / TP
    nbelow = prod.groupby("Division").Below.agg(["sum", "count"])

    cols = st.columns(max(len(dv), 1))
    for col, (_, x) in zip(cols, dv.iterrows()):
        nb, n = int(nbelow.loc[x.Division, "sum"]), int(nbelow.loc[x.Division, "count"])
        col.metric(f"{x.Division} margin", pct(x.Margin), f"{(x.Margin - cm) * 100:+.1f} pts vs company")
        col.caption(f"{nb} of {plural(n, 'product')} below the {pct(threshold, 0)} threshold. "
                    f"{pct(x.RevShare)} of revenue, {pct(x.ProfShare)} of profit.")

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Revenue vs profit by division")
        fig = go.Figure()
        fig.add_bar(x=dv.Division, y=dv.Sales, name="Sales", marker_color=GREY,
                    text=[f"${v:,.0f}" for v in dv.Sales], textposition="outside",
                    hovertemplate="%{x}<br>Sales: $%{y:,.2f}<extra></extra>")
        fig.add_bar(x=dv.Division, y=dv.GP, name="Gross Profit", marker_color=OK,
                    text=[f"${v:,.0f}" for v in dv.GP], textposition="outside",
                    hovertemplate="%{x}<br>Gross profit: $%{y:,.2f}<extra></extra>")
        style_fig(fig, 420).update_layout(barmode="group", yaxis=dict(title="$", range=[0, dv.Sales.max() * 1.15]),
                                          legend=dict(orientation="h", y=1.08, x=0))
        st.plotly_chart(fig, width="stretch")
        note("sales and profit in dollars for each division. Chocolate is so large that the others look tiny, "
             "so the exact amount is written on each bar.")
    with c2:
        st.subheader("Gross margin by division")
        fig = go.Figure(go.Bar(x=dv.Division, y=dv.Margin * 100, marker_color=[DIV_COLORS[x] for x in dv.Division],
                               text=[pct(m) for m in dv.Margin], textposition="inside",
                               hovertemplate="%{x}<br>Margin: %{y:.1f}%<extra></extra>"))
        fig.add_hline(y=cm * 100, line_dash="dash", line_color="#333",
                      annotation_text=f"Company {pct(cm)}", annotation_position="top right")
        fig.add_hline(y=threshold * 100, line_dash="dot", line_color=BELOW,
                      annotation_text=f"Threshold {pct(threshold, 0)}", annotation_position="bottom right")
        style_fig(fig, 420).update_layout(yaxis=dict(title="Gross margin %", range=[0, 100]))
        st.plotly_chart(fig, width="stretch")
        note("the margin of each division against the company margin (black dashes) and your threshold (red dots).")

    st.subheader("Monthly gross margin by division")
    m = df.dropna(subset=["Order Date"]).assign(Month=lambda x: x["Order Date"].dt.to_period("M").dt.to_timestamp())
    mm = m.groupby(["Month", "Division"]).agg(Sales=("Sales", "sum"), GP=("Gross Profit", "sum")).reset_index()
    mm["Margin"] = mm.GP / mm.Sales * 100
    months = pd.date_range(mm.Month.min(), mm.Month.max(), freq="MS")
    fig = go.Figure()
    for dname in dv.Division:
        s = mm[mm.Division == dname].set_index("Month").Margin.reindex(months)
        fig.add_scatter(x=months, y=s, name=dname, mode="lines+markers", connectgaps=False,
                        line=dict(color=DIV_COLORS[dname]), customdata=months.strftime("%m-%Y"),
                        hovertemplate=dname + "<br>%{customdata}<br>Margin: %{y:.1f}%<extra></extra>")
    style_fig(fig, 420).update_layout(yaxis_title="Gross margin %", xaxis=dict(tickformat="%m-%Y", dtick="M2"),
                                      legend=dict(orientation="h", y=1.08, x=0))
    st.plotly_chart(fig, width="stretch")
    note("how each division's margin moves month by month (MM-YYYY). Gaps are months with no sales for that division.")

    vol = (mm.groupby("Division").Margin.agg(Months="count", Average="mean", SD="std", Low="min", High="max")
           .reindex(dv.Division).reset_index())
    vol["Volatility"] = vol.SD.apply(lambda s: "Not enough months" if pd.isna(s)
                                     else "Stable" if s < 2 else "Moderate" if s <= 5 else "High")
    vol = vol.rename(columns={"Months": "Months with sales", "Average": "Average monthly margin %",
                              "SD": "Standard deviation (pts)", "Low": "Lowest month %", "High": "Highest month %"})
    table(vol, fmt={c: "{:.1f}" for c in vol.columns if c.endswith("%") or c.endswith("(pts)")})
    note("the Margin Volatility KPI. Stable is under 2 pts, Moderate is 2 to 5 pts, High is above 5 pts. "
         "Months with no sales for a division are left out, not counted as zero.")

# ---------------------------------------------------------------- Tab 3: cost vs margin
with tab3:
    nb = int(prod.Below.sum())
    st.markdown(f"**{nb} of {plural(len(prod), 'product')}** {'is' if nb == 1 else 'are'} under the "
                f"{pct(threshold, 0)} threshold line.")
    st.subheader("Cost vs sales by product")
    fig = go.Figure()
    for a in ACTION_ORDER:
        x = prod[prod.Action == a]
        if x.empty:
            continue
        fig.add_scatter(x=x.Sales, y=x.Cost, mode="markers", name=a,
                        marker=dict(size=15, color=ACTION_COLORS[a],
                                    line=dict(width=[3 if b else 1 for b in x.Below],
                                              color=[BELOW if b else "white" for b in x.Below])),
                        text=x["Product Name"], customdata=np.c_[x.Margin * 100, x.RevShare * 100],
                        hovertemplate="<b>%{text}</b><br>Sales: $%{x:,.2f}<br>Cost: $%{y:,.2f}"
                                      "<br>Margin: %{customdata[0]:.1f}%<br>Share of revenue: %{customdata[1]:.2f}%"
                                      "<extra></extra>")
    lo, hi = max(prod.Sales.min() / 2, 0.5), prod.Sales.max() * 2
    if threshold < 1:
        fig.add_scatter(x=[lo, hi], y=[lo * (1 - threshold), hi * (1 - threshold)], mode="lines",
                        name=f"Threshold line ({pct(threshold, 0)} margin)", line=dict(color=BELOW, dash="dot"),
                        hoverinfo="skip")
    for i, (_, x) in enumerate(prod[prod.Below & (prod.Cost > 0)].sort_values("Sales").iterrows()):
        fig.add_annotation(x=np.log10(x.Sales), y=np.log10(x.Cost), text=x["Product Name"], showarrow=False,
                           yshift=18 if i % 2 == 0 else -18, font=dict(size=11, color=BELOW),
                           bgcolor="rgba(255,255,255,0.85)")
    style_fig(fig, 560).update_layout(xaxis=dict(title="Sales ($, log scale)", type="log", showgrid=True,
                                                 gridcolor="#eeeeee"),
                                      yaxis=dict(title="Cost ($, log scale)", type="log"),
                                      legend=dict(orientation="h", y=-0.18, x=0))
    st.plotly_chart(fig, width="stretch")
    note("one dot per product. Dots above the red dotted line have a margin below your threshold, so they are "
         "outlined and named in red. The colour shows the Day 4 action flag. A log scale is used because the Wonka "
         "Bars sell far more than the rest.")

    st.subheader("Margin risk flags")
    rk = prod.copy()
    rk["o"] = rk.Action.map({a: i for i, a in enumerate(ACTION_ORDER)})
    rk = rk.sort_values(["o", "Sales"], ascending=[True, False]).reset_index(drop=True)
    tbl = pd.DataFrame({
        "Product": rk["Product Name"], "Division": rk.Division,
        "Gross Margin %": rk.Margin * 100, "Share of Revenue %": rk.RevShare * 100,
        "Cost as % of Sales": rk.CostRatio * 100, "Below threshold": np.where(rk.Below, "Yes", "No"),
        "Action": rk.Action, "Reason": rk.Reason,
    })
    table(tbl, tbl.style.apply(lambda r: [RED_ROW if rk.Below[r.name] else "" for _ in r], axis=1),
          widths={"Product": "medium", "Action": "medium", "Reason": "large"},
          fmt={"Gross Margin %": "{:.1f}", "Share of Revenue %": "{:.2f}", "Cost as % of Sales": "{:.1f}"})
    note("the Day 4 action for every product, most urgent first. Rows in red are below your threshold. "
         "Rules: discontinuation review if margin is under 20% and revenue share is under 1%. Repricing review if margin "
         "is under 60% and revenue share is 1% or more (low priority if under 1%). Cost renegotiation if margin is "
         "60% or more but under the company margin. Otherwise keep and protect.")

# ---------------------------------------------------------------- Tab 4: concentration
with tab4:
    ps, pp = pareto(df, "Product Name", "Sales"), pareto(df, "Product Name", "Gross Profit")
    below_profit = prod.loc[prod.Below, "GP"].sum() / TP if TP else 0

    k1, k2, k3 = st.columns(3)
    k1.metric("Products giving 80% of revenue", f"{int(ps.In80.sum())} of {len(ps)}")
    k2.metric("Products giving 80% of profit", f"{int(pp.In80.sum())} of {len(pp)}")
    k3.metric(f"Profit from products below {pct(threshold, 0)}", pct(below_profit))

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Pareto of revenue by product")
        st.plotly_chart(pareto_chart(ps, OK, "revenue"), width="stretch")
    with c2:
        st.subheader("Pareto of profit by product")
        st.plotly_chart(pareto_chart(pp, "#27ae60", "profit"), width="stretch")
    note("products from largest to smallest. Coloured bars are the products needed to reach 80% of the total, "
         "and grey bars are the rest. The black line is the running total.")

    st.subheader("Dependency indicators")
    rows = []
    top_p = ps.iloc[0]
    rows.append(["Largest product", top_p.Name, top_p.Share, pp.set_index("Name").Share.get(top_p.Name, 0)])
    for lvl, key in (("Region", "Region"), ("State (top 5)", "State/Province")):
        g = df.groupby(key).agg(S=("Sales", "sum"), G=("Gross Profit", "sum")).sort_values("S", ascending=False)
        if lvl.startswith("State"):
            g = g.head(5)
        for n, x in g.iterrows():
            rows.append([lvl, n, x.S / TS, x.G / TP])
    dep = pd.DataFrame(rows, columns=["Level", "Name", "Share of Revenue %", "Share of Profit %"])
    dep["Flag"] = np.where(dep[["Share of Revenue %", "Share of Profit %"]].max(axis=1) > RISK,
                           "Over-dependency risk", "No risk")
    dep[["Share of Revenue %", "Share of Profit %"]] *= 100
    table(dep, dep.style.apply(lambda r: [RED_ROW if r.Flag != "No risk" else "" for _ in r], axis=1),
          widths={"Name": "medium"}, fmt={"Share of Revenue %": "{:.1f}", "Share of Profit %": "{:.1f}"})
    note("whether the business leans too hard on one product, region or state. Anything bringing more than 25% "
         "of revenue or profit is flagged in red.")
