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
HIGH_SALES = 0.05      # high sales = 5% or more of total revenue
HIGH_MARGIN = 0.60     # high margin = 60% or more
RISK = 0.25            # over-dependency if one product, region or state brings more than 25%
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


def md_money(x):
    """Money for st.markdown and st.caption. The $ is escaped, because two $ signs in one line
    would otherwise be shown as a maths formula."""
    return money(x).replace("$", "\\$")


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


def pct_s(x):
    """Percent with one decimal, without a trailing .0 (50% rather than 50.0%)."""
    return f"{x * 100:.1f}".rstrip("0").rstrip(".") + "%"


def join_names(names):
    names = list(names)
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def note(text, how=None):
    """One short line under a chart. Longer rules go in a closed 'How this is worked out' section."""
    st.caption("**What this shows:** " + text)
    if how:
        with st.expander("How this is worked out"):
            st.caption(how)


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
                                  help="Leave this empty to use the Nassau Candy order data that comes with the dashboard. You can also upload the raw file, or any CSV file with the same columns.")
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

with st.sidebar.expander("Data Quality (technical checks)", expanded=False):
    st.caption("You do not need this to read the dashboard. It shows the checks run on the data file.")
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
    """One row per product with its margin, shares, group and action, worked out on the filtered data."""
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
                                        f"A price rise of about {x.PriceGap * 100:.0f}% would reach the company margin, "
                                        "assuming customers keep buying the same amount.")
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
                          help="Products with a gross margin below this level are marked in red on every tab. They are never hidden. It starts at 60%, the level we count as a high margin.") / 100
    search = st.text_input("Product search", key="f_search", placeholder="Type part of a product name")
    st.button("Reset filters", on_click=reset_filters, width="stretch")

mask = data["Order Date"].dt.date.between(start, end) & data["Division"].isin(divs)
if search.strip():
    mask &= data["Product Name"].str.contains(search.strip(), case=False, regex=False)
df = data[mask]

# ---------------------------------------------------------------- colour
# The accent colour is set in .streamlit/config.toml. That file is only read when Streamlit starts, and older
# Streamlit versions or a saved browser theme can ignore it, so the same colour is also set here.
# Strong red is kept for one meaning only: below the margin threshold.
ACCENT = "#C2694B"     # slider, tabs, tick box, switch, calendar
CHIP_BG = "#C2694B"    # division chips
CHIP_TEXT = "#ffffff"
_t = round(threshold * 100)
st.markdown(f"""<style>
span[data-baseweb="tag"] {{ background-color: {CHIP_BG} !important; color: {CHIP_TEXT} !important; }}
span[data-baseweb="tag"] * {{ color: {CHIP_TEXT} !important; fill: {CHIP_TEXT} !important; }}
[data-testid="stSlider"] div[role="slider"] {{ background-color: {ACCENT} !important; }}
[data-testid="stSliderThumbValue"] {{ color: {ACCENT} !important; }}
[data-testid="stSlider"] div:has(> div[role="slider"]) {{
  background-image: linear-gradient(to right, {ACCENT} 0%, {ACCENT} {_t}%, rgba(151,166,195,0.25) {_t}%,
                                    rgba(151,166,195,0.25) 100%) !important; }}
button[role="tab"][aria-selected="true"], button[role="tab"][aria-selected="true"] p,
button[role="tab"]:hover, button[role="tab"]:hover p {{ color: {ACCENT} !important; }}
div[data-baseweb="tab-highlight"] {{ background-color: {ACCENT} !important; }}
label[data-baseweb="checkbox"]:has(input[aria-checked="true"]) > span {{
  background-color: {ACCENT} !important; border-color: {ACCENT} !important; }}
label[data-baseweb="checkbox"]:has(input[aria-checked="true"]) > div:first-child {{ background-color: {ACCENT} !important; }}
[data-baseweb="input"]:focus-within, [data-baseweb="select"] > div:focus-within,
[data-testid="stTextInputRootElement"]:focus-within, [data-testid="stDateInput"] input:focus {{ border-color: {ACCENT} !important; }}
div[aria-label^="Selected"]::after, div[aria-label^="Choose"]:hover::after {{
  background-color: {ACCENT} !important; border-color: {ACCENT} !important; }}
</style>""", unsafe_allow_html=True)

# ---------------------------------------------------------------- header + KPI cards
st.title("Nassau Candy Distributor: Product Line Profitability")
st.caption("Which products and divisions make money, where margins are weak, and how much the business relies on "
           "a few products and regions. Use the filters on the left to change the view.")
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


def key_findings():
    """Plain sentences worked out from the filtered data. A sentence that does not apply is left out."""
    def cents(m):
        return f"{m * 100:.0f} cents"

    out = []
    ps0 = pareto(df, "Product Name", "Sales")
    n80, n = int(ps0.In80.sum()), len(ps0)
    line = f"Most of the money comes from just {n80} of the {plural(n, 'product')}."
    wonka = prod[prod["Product Name"].str.startswith("Wonka Bar")]
    if len(wonka) > 1 and ps0[ps0.In80].Name.str.startswith("Wonka Bar").all():
        line += (f" The {len(wonka)} Wonka Bars bring in about {wonka.RevShare.sum() * 100:.0f} of every "
                 "100 dollars of sales.")
    out.append(line)
    dvm = df.groupby("Division").agg(S=("Sales", "sum"), G=("Gross Profit", "sum"))
    dvm["M"] = dvm.G / dvm.S
    if len(dvm) > 1:
        w = dvm.M.idxmin()
        if dvm.M[w] < cm:
            out.append(f"The {w} division makes the least profit on what it sells. It keeps about "
                       f"{cents(dvm.M[w])} of every dollar, while the company as a whole keeps about {cents(cm)}.")
    for _, x in prod[prod.Action == "Discontinuation review"].iterrows():
        out.append(f"{x['Product Name']} makes almost no profit. It keeps less than {np.ceil(x.Margin * 100):.0f} "
                   "cents of every dollar it sells, so it should be reviewed to see if it is worth keeping.")
    for _, x in prod[prod.Action == "Repricing review"].iterrows():
        out.append(f"{x['Product Name']} sells well but makes a low profit, only {cents(x.Margin)} on every dollar. "
                   f"Its price would need to go up by about {x.PriceGap * 100:.0f}% to match the rest of the company, "
                   "assuming customers keep buying the same amount.")
    rg = df.groupby("Region").Sales.sum().sort_values(ascending=False) / TS
    big = rg[rg > RISK]
    if len(rg) > 1 and len(big) == 1:
        out.append(f"One region, {big.index[0]}, brings in about {big.iloc[0] * 100:.0f}% of all sales. "
                   "If sales drop there, the whole business would feel it.")
    elif len(rg) > 1 and len(big) > 1:
        num = "Two" if len(big) == 2 else str(len(big))
        out.append(f"{num} regions, {join_names(big.index)}, bring in about {big.sum() * 100:.0f}% of all sales. "
                   "If sales drop in " + ("either" if len(big) == 2 else "any") + " of them, the whole business would feel it.")
    return out


with kpi.container(border=True):
    st.markdown("**Key findings**")
    st.markdown("\n".join(f"- {t}" for t in key_findings()))

# ---------------------------------------------------------------- Tab 1: products
with tab1:
    nb = int(prod.Below.sum())
    st.markdown(f"**{nb} of {plural(len(prod), 'product')}** {'is' if nb == 1 else 'are'} below the "
                f"{pct(threshold, 0)} margin threshold (shown in red).")

    st.subheader("Sales and profit over time")
    tm = (df.dropna(subset=["Order Date"]).assign(Month=lambda x: x["Order Date"].dt.to_period("M").dt.to_timestamp())
          .groupby("Month").agg(Sales=("Sales", "sum"), GP=("Gross Profit", "sum")))
    tm = tm.reindex(pd.date_range(tm.index.min(), tm.index.max(), freq="MS"), fill_value=0)
    yr = df.dropna(subset=["Order Date"]).groupby(df["Order Date"].dt.year).agg(
        Sales=("Sales", "sum"), GP=("Gross Profit", "sum"), Months=("Order Date", lambda x: x.dt.month.nunique()))
    full = yr[yr.Months == 12]
    if len(full) >= 2:
        a, b = full.index[-2], full.index[-1]
        sg = full.Sales[b] / full.Sales[a] - 1 if full.Sales[a] else 0
        gg = full.GP[b] / full.GP[a] - 1 if full.GP[a] else 0
        word = lambda v: f"{abs(v) * 100:.1f}% {'higher' if v >= 0 else 'lower'}"
        st.markdown(f"Sales in {b} were **{word(sg)}** than in {a}, and profit was **{word(gg)}**. "
                    f"({b}: sales {md_money(full.Sales[b])}, profit {md_money(full.GP[b])}. "
                    f"{a}: sales {md_money(full.Sales[a])}, profit {md_money(full.GP[a])}.)")
    fig = go.Figure()
    fig.add_scatter(x=tm.index, y=tm.Sales, name="Total Sales", mode="lines+markers", line=dict(color=GREY, width=2.5),
                    customdata=tm.index.strftime("%m-%Y"), hovertemplate="%{customdata}<br>Sales: $%{y:,.2f}<extra></extra>")
    fig.add_scatter(x=tm.index, y=tm.GP, name="Gross Profit", mode="lines+markers", line=dict(color=OK, width=2.5),
                    customdata=tm.index.strftime("%m-%Y"), hovertemplate="%{customdata}<br>Profit: $%{y:,.2f}<extra></extra>")
    style_fig(fig, 380).update_layout(yaxis=dict(title="Amount ($)", tickprefix="$", rangemode="tozero"),
                                      xaxis=dict(tickformat="%m-%Y", dtick="M2"), legend=dict(orientation="h", y=1.1, x=0))
    st.plotly_chart(fig)
    note("total sales and gross profit for the whole company, month by month (MM-YYYY). The gap between the two "
         "lines is the cost.",
         "The year-on-year comparison is only shown when the date range covers two full calendar years. "
         "Months with no orders in the selected view are shown as zero.")

    st.subheader("Margin leaderboard")
    st.caption("**Key:** Group shows how big a seller the product is. A small seller can still have a high margin.")
    all_cols = st.checkbox("Show all columns", key="lb_all")
    lb = prod.sort_values("Margin", ascending=False).reset_index(drop=True)
    show = pd.DataFrame({
        "Rank": range(1, len(lb) + 1), "Product": lb["Product Name"], "Division": lb.Division,
        "Gross Margin %": lb.Margin * 100, "Gross Profit ($)": lb.GP, "Sales ($)": lb.Sales,
        "Profit per Unit ($)": lb.ProfitPerUnit, "Share of Profit %": lb.ProfShare * 100, "Group": lb.Group,
    })
    if not all_cols:
        show = show[["Rank", "Product", "Division", "Gross Margin %", "Gross Profit ($)", "Group"]]
    below = lb.Below.values
    table(show, show.style.apply(lambda r: [RED_ROW if below[r.name] else "" for _ in r], axis=1),
          widths={"Rank": "small", "Product": "large", "Group": "medium"},
          fmt={k: v for k, v in {"Gross Margin %": "{:.1f}", "Gross Profit ($)": "{:,.2f}", "Sales ($)": "{:,.2f}",
               "Profit per Unit ($)": "{:,.2f}", "Share of Profit %": "{:.2f}"}.items() if k in show.columns})
    note("every product, from the highest margin to the lowest. Red rows are below your threshold.",
         "High profit / high margin: 5% or more of total revenue and a margin of 60% or more. High sales / low "
         "margin: 5% or more of total revenue but a margin under 60%. Low sales / low profit: under 5% of total "
         "revenue, so it adds little profit in dollars even when its margin is high.")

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
        st.plotly_chart(fig)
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
        st.plotly_chart(fig)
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
        col.metric(f"{x.Division} margin", pct(x.Margin), f"{(x.Margin - cm) * 100:+.1f} points vs company margin")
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
        style_fig(fig, 420).update_layout(barmode="group", yaxis=dict(title="Amount ($)", tickprefix="$",
                                                                             range=[0, dv.Sales.max() * 1.15]),
                                          legend=dict(orientation="h", y=1.08, x=0))
        st.plotly_chart(fig)
        note("sales and profit in dollars for each division. The exact amount is written on each bar.")
    with c2:
        st.subheader("Gross margin by division")
        fig = go.Figure(go.Bar(x=dv.Division, y=dv.Margin * 100, marker_color=[DIV_COLORS[x] for x in dv.Division],
                               text=[pct(m) for m in dv.Margin], textposition="inside", insidetextanchor="middle",
                               textfont=dict(color="white", size=14),
                               hovertemplate="%{x}<br>Margin: %{y:.1f}%<extra></extra>"))
        fig.add_hline(y=cm * 100, line_dash="dash", line_color="#333",
                      annotation_text=f"Company {pct(cm)}", annotation_position="top right")
        fig.add_hline(y=threshold * 100, line_dash="dot", line_color=BELOW,
                      annotation_text=f"Threshold {pct(threshold, 0)}", annotation_position="bottom right")
        style_fig(fig, 420).update_layout(yaxis=dict(title="Gross margin %", range=[0, 100]))
        st.plotly_chart(fig)
        note("the margin of each division against the company margin (black dashes) and your threshold (red dots).")

    st.subheader("Monthly gross margin by division")
    gap_txt = ""
    _mm = df.dropna(subset=["Order Date"]).assign(M=lambda x: x["Order Date"].dt.to_period("M"))
    _tot = _mm.M.nunique()
    _gaps = [(k, v) for k, v in _mm.groupby("Division").M.nunique().reindex(dv.Division).items() if v < _tot]
    if _gaps:
        gap_txt = " " + " ".join(f"{k} sold in only {v} of {_tot} months." for k, v in _gaps)
    st.caption("Gaps in a line mean that division had no sales that month." + gap_txt)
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
    fig.add_hline(y=cm * 100, line_dash="dash", line_color="#7f8c8d",
                  annotation_text=f"Company {pct(cm)}", annotation_position="bottom right",
                  annotation_bgcolor="rgba(255,255,255,0.85)")
    style_fig(fig, 420).update_layout(yaxis_title="Gross margin %", xaxis=dict(tickformat="%m-%Y", dtick="M2"),
                                      legend=dict(orientation="h", y=1.08, x=0))
    st.plotly_chart(fig)
    note("how each division's margin moves month by month (MM-YYYY), against the company margin (grey dashes).")

    vol = (mm.groupby("Division").Margin.agg(Months="count", Average="mean", SD="std", Low="min", High="max")
           .reindex(dv.Division).reset_index())
    vol["Volatility"] = vol.SD.apply(lambda s: "Not enough months" if pd.isna(s)
                                     else "Stable" if s < 2 else "Moderate" if s <= 5 else "High")
    vol = vol.rename(columns={"Months": "Months with sales", "Average": "Average monthly margin %",
                              "SD": "Monthly swing (std. dev., points)", "Low": "Lowest month %", "High": "Highest month %"})
    table(vol, fmt={c: "{:.1f}" for c in vol.columns if c.endswith("%") or c.endswith("points)")})
    note("how steady each division's margin is from month to month.",
         "The monthly swing is the standard deviation of the monthly margin, in percentage points. Stable means a "
         "swing under 2 points, Moderate means 2 to 5 points, and High means more than 5 points. Months with no "
         "sales for a division are left out, not counted as zero.")
    for _, v in vol.iterrows():
        dsales = dv.set_index("Division").Sales.get(v.Division, 0)
        if v.Volatility == "High" and TS and dsales / TS < 0.01:
            st.caption(f"**Please note:** {v.Division} sales are very small ({md_money(dsales)} in total, "
                       f"{pct(dsales / TS)} of revenue), so a single order can move its monthly margin a lot. "
                       "Its High rating comes from these small numbers. It is not a big risk to the business.")

# ---------------------------------------------------------------- Tab 3: cost vs margin
with tab3:
    nb = int(prod.Below.sum())
    st.markdown(f"**{nb} of {plural(len(prod), 'product')}** {'is' if nb == 1 else 'are'} under the "
                f"{pct(threshold, 0)} threshold line.")
    st.subheader("Cost as % of sales by product")
    detailed = st.toggle("Detailed view (cost vs sales, log scale)", key="cost_detail")
    if not detailed:
        cr = prod.sort_values("CostRatio")
        fig = go.Figure()
        for a in ACTION_ORDER:
            x = cr[cr.Action == a]
            if x.empty:
                continue
            fig.add_bar(x=x.CostRatio * 100, y=x["Product Name"], orientation="h", name=a, marker_color=ACTION_COLORS[a],
                        text=[f"{v * 100:.1f}%" for v in x.CostRatio], textposition="outside",
                        customdata=np.c_[x.Margin * 100], hovertemplate="%{y}<br>Cost: %{x:.1f}% of sales"
                                                                   "<br>Margin: %{customdata[0]:.1f}%<extra></extra>")
        fig.add_vline(x=(1 - threshold) * 100, line_dash="dot", line_color=BELOW,
                      annotation_text=f"{pct(1 - threshold, 0)} cost = {pct(threshold, 0)} margin",
                      annotation_position="top", annotation_font_color=BELOW)
        style_fig(fig, 560).update_layout(xaxis=dict(title="Cost as % of sales", range=[0, 105]),
                                          yaxis=dict(categoryorder="array", categoryarray=list(cr["Product Name"])),
                                          legend=dict(orientation="h", y=-0.2, x=0), margin=dict(t=40, b=90))
        st.plotly_chart(fig)
        note(f"how much of each sale goes on cost. Bars past the red line keep less than {pct(threshold, 0)} as profit.",
             "Cost as % of sales and margin always add up to 100%. So a cost of 40% means a margin of 60%. The colour "
             "shows the suggested action (the rules are under the table below). Switch on the detailed view to see "
             "sales and cost in dollars.")
    if detailed:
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
                                                     gridcolor="#eeeeee", dtick=1, tickprefix="$", tickformat=",.0f"),
                                          yaxis=dict(title="Cost ($, log scale)", type="log", dtick=1, tickprefix="$",
                                                     tickformat=",.0f"),
                                          legend=dict(orientation="h", y=-0.18, x=0))
        st.plotly_chart(fig)
        note("one dot per product. Dots above the red dotted line have a margin below your threshold.",
             "Dots below the threshold are outlined and named in red. The colour shows the suggested action (the "
             "rules are under the table below). A log scale is used because the Wonka Bars sell far more than the rest.")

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
    def action_cell(v):
        text = "#000" if v == "Repricing review (low priority)" else "#fff"
        return f"background-color:{ACTION_COLORS.get(v, GREY)}; color:{text}; font-weight:600;"

    sty = (tbl.style.apply(lambda r: [RED_ROW if rk.Below[r.name] else "" for _ in r], axis=1)
           .map(action_cell, subset=["Action"]))
    table(tbl, sty,
          widths={"Product": "medium", "Action": "medium", "Reason": "large"},
          fmt={"Gross Margin %": "{:.1f}", "Share of Revenue %": "{:.2f}", "Cost as % of Sales": "{:.1f}"})
    note("the suggested action for every product, most urgent first. Red rows are below your threshold.",
         "Discontinuation review: margin under 20% and under 1% of revenue. Repricing review: margin under 60% and "
         "1% or more of revenue (low priority if under 1% of revenue). Cost renegotiation: margin of 60% or more but "
         "under the company margin. Keep and protect: margin at or above the company margin.")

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
        st.subheader("Revenue by product (80/20 view)")
        st.plotly_chart(pareto_chart(ps, OK, "revenue"))
    with c2:
        st.subheader("Profit by product (80/20 view)")
        st.plotly_chart(pareto_chart(pp, "#27ae60", "profit"))
    note("the products that make up 80% of the total are coloured. Grey bars are the rest.",
         "This is a Pareto (80/20) view. Products are sorted from largest to smallest. The black line is the running "
         "total, and the red dashed line marks 80%. In many businesses a few products bring most of the money.")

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
    note("whether the business leans too hard on one product, region or state. Red rows bring more than 25%.",
         "A product, region or state is flagged as an over-dependency risk when it brings more than 25% of total "
         "revenue or of total profit. The table shows the largest product, every region and the top 5 states.")
