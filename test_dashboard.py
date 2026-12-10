"""
Checks for the Nassau Candy dashboard.

Run from this folder:   python test_dashboard.py
It opens the app in Streamlit's test runner, moves every filter, loads other files
(raw, damaged, wrong) and compares the numbers with an independent pandas calculation
and with the Day 2 to 4 results. It prints one line per check and a summary.

"""
import datetime as dt
import os
import sys
import tempfile
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

HERE = Path(__file__).resolve().parent
APP = str(HERE / "app.py")
sys.path.insert(0, str(HERE))
import data_quality as dq  # noqa: E402


def find(name):
    for p in (HERE / name, HERE / "data" / name, HERE.parent / name):
        if p.exists():
            return p
    return None


CLEAN = find("Nassau Candy Distributor - Cleaned.csv")
RAW = find("Nassau Candy Distributor.csv")
results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(("PASS " if ok else "FAIL ") + name + (f"  ({detail})" if detail and not ok else ""))


def run(data_file=None):
    if data_file:
        os.environ["NASSAU_DATA_FILE"] = str(data_file)
    else:
        os.environ.pop("NASSAU_DATA_FILE", None)
    return AppTest.from_file(APP, default_timeout=120).run()


def metrics(at):
    """Card values as shown. For the 4 KPI cards the exact number from the hover help is used,
    except Gross Margin % which is compared as shown (one decimal)."""
    out = {}
    for m in at.metric:
        out[m.label] = m.value
        h = m.proto.help or ""
        if m.label in ("Total Sales", "Gross Profit", "Units Sold") and h.startswith("Exact: "):
            out[m.label] = h[len("Exact: "):].replace(" units", "")
    return out


def shown(at):
    return {m.label: m.value for m in at.metric}


def tables_text(at):
    return " ".join(str(t.value.to_string()) if hasattr(t.value, "to_string") else str(t.value) for t in at.table)


def expected(d, start=None, end=None, divs=None, search=""):
    """Independent numbers straight from pandas, without the app's code."""
    x = d.copy()
    x["OD"] = pd.to_datetime(x["Order Date"], format="%d-%m-%Y")
    if start:
        x = x[(x.OD.dt.date >= start) & (x.OD.dt.date <= end)]
    if divs is not None:
        x = x[x.Division.isin(divs)]
    if search:
        x = x[x["Product Name"].str.contains(search, case=False, regex=False)]
    s, g = x.Sales.sum(), x["Gross Profit"].sum()
    return {"Total Sales": f"${s:,.2f}", "Gross Profit": f"${g:,.2f}",
            "Gross Margin %": f"{g / s * 100:.1f}%" if s else None, "Units Sold": f"{int(x.Units.sum()):,}"}


def same_kpis(at, exp):
    m = metrics(at)
    return all(m.get(k) == v for k, v in exp.items()), {k: m.get(k) for k in exp}


base = pd.read_csv(CLEAN)

#  1. default view matches Day 2 to 4
print("\n== 1. Default view vs Day 2 to 4 results ==")
at = run()
check("App opens with no error", not at.exception, str(at.exception))
m = metrics(at)
check("Total sales $141,783.63 (Day 2)", m.get("Total Sales") == "$141,783.63", m.get("Total Sales"))
check("Gross profit $93,442.80 (Day 2)", m.get("Gross Profit") == "$93,442.80", m.get("Gross Profit"))
check("Company margin 65.9% (Day 2)", m.get("Gross Margin %") == "65.9%", m.get("Gross Margin %"))
check("Chocolate margin 67.4% (Day 3)", m.get("Chocolate margin") == "67.4%")
check("Sugar margin 66.6% (Day 3)", m.get("Sugar margin") == "66.6%")
check("Other margin 44.8% (Day 3)", m.get("Other margin") == "44.8%")
check("5 of 15 products give 80% of revenue (Day 4)", m.get("Products giving 80% of revenue") == "5 of 15")
check("5 of 15 products give 80% of profit (Day 4)", m.get("Products giving 80% of profit") == "5 of 15")
txt = tables_text(at)
for word, n in [("Discontinuation review", 1), ("Repricing review (low priority)", 4), ("Cost renegotiation", 4),
                ("Keep and protect", 5)]:
    check(f"Day 4 action flag count: {n} x {word}", txt.count(word) == n, f"found {txt.count(word)}")
check("Day 4 action flag count: 1 x Repricing review (main)",
      txt.count("Repricing review") - txt.count("Repricing review (low priority)") == 1)
check("Pacific and Atlantic flagged as over-dependency (Day 4)", txt.count("Over-dependency risk") == 2)
check("Volatility: Chocolate Stable, Sugar and Other High (Day 3)",
      txt.count("Stable") == 1 and txt.count("High") >= 2)
check("6 of 15 products below the 60% threshold",
      any("6 of 15 products" in md.value for md in at.markdown))
sh = shown(at)
check("KPI cards show short numbers ($141.8K, $93.4K, 65.9%, 38.7K)",
      (sh.get("Total Sales"), sh.get("Gross Profit"), sh.get("Gross Margin %"), sh.get("Units Sold"))
      == ("$141.8K", "$93.4K", "65.9%", "38.7K"), str(sh))
check("Hover help on each KPI card gives the exact number",
      all((m.proto.help or "").startswith("Exact: ") for m in at.metric if m.label in
          ("Total Sales", "Gross Profit", "Gross Margin %", "Units Sold")))
check("Only the 4 main tabs are shown", len(at.tabs) == 4 and not any("Data Quality" in t.label for t in at.tabs),
      str([t.label for t in at.tabs]))
check("Sidebar Data Quality panel has both download buttons",
      len([b for b in at.sidebar.get("download_button")]) == 2)
check("Filter summary line shows the full date range in DD-MM-YYYY",
      any("02-01-2024" in i.value and "31-12-2025" in i.value for i in at.info))

#  2. each filter on its own
print("\n== 2. Each filter on its own ==")
cases = [
    ("Date range 01-01-2025 to 31-03-2025", dict(start=dt.date(2025, 1, 1), end=dt.date(2025, 3, 31))),
    ("Single day 15-06-2024", dict(start=dt.date(2024, 6, 15), end=dt.date(2024, 6, 15))),
    ("Division: Sugar only", dict(divs=["Sugar"])),
    ("Division: Other only", dict(divs=["Other"])),
    ("Division: Sugar and Other", dict(divs=["Sugar", "Other"])),
    ("Search: wonka (lower case)", dict(search="wonka")),
    ("Search: WONKA (capitals)", dict(search="WONKA")),
    ("Search: Kazookles", dict(search="Kazookles")),
]
for name, c in cases:
    at = run()
    if "start" in c:
        at.date_input(key="f_dates").set_value((c["start"], c["end"])).run()
    if "divs" in c:
        at.multiselect(key="f_divs").set_value(c["divs"]).run()
    if "search" in c:
        at.text_input(key="f_search").set_value(c["search"]).run()
    exp = expected(base, c.get("start"), c.get("end"), c.get("divs"), c.get("search", ""))
    ok, got = same_kpis(at, exp)
    check(f"{name}: no error and KPIs match pandas", ok and not at.exception, f"got {got}, expected {exp}")

#  3. threshold slider
print("\n== 3. Margin threshold slider ==")
pm = base.groupby("Product Name")[["Gross Profit", "Sales"]].sum()
pm = pm["Gross Profit"] / pm["Sales"]
for thr in (0, 50, 60, 70, 100):
    n_below = int((pm < thr / 100).sum())   # worked out independently with pandas
    at = run()
    at.slider(key="f_thr").set_value(thr).run()
    ok = any(f"{n_below} of 15 products" in md.value for md in at.markdown)
    same, _ = same_kpis(at, expected(base))
    check(f"Threshold {thr}%: {n_below} products marked, nothing hidden (totals unchanged)", ok and same and not at.exception)

#  4. combined filters and odd cases
print("\n== 4. Combined filters and odd cases ==")
at = run()
at.date_input(key="f_dates").set_value((dt.date(2024, 7, 1), dt.date(2024, 12, 31))).run()
at.multiselect(key="f_divs").set_value(["Chocolate"]).run()
at.text_input(key="f_search").set_value("bar").run()
at.slider(key="f_thr").set_value(66).run()
exp = expected(base, dt.date(2024, 7, 1), dt.date(2024, 12, 31), ["Chocolate"], "bar")
ok, got = same_kpis(at, exp)
check("All four filters together: KPIs match pandas", ok and not at.exception, f"{got} vs {exp}")

at = run()
at.text_input(key="f_search").set_value("zzz").run()
check("Search with no match: friendly message, no error",
      not at.exception and any("No orders match" in w.value for w in at.warning))

at = run()
at.multiselect(key="f_divs").set_value([]).run()
check("No division picked: asks to pick one, no error",
      not at.exception and any("No division is selected" in w.value for w in at.warning))

at = run()
at.date_input(key="f_dates").set_value((dt.date(2024, 3, 3),)).run()
check("Only a start date picked: treated as one day, no error", not at.exception)

at = run()
at.multiselect(key="f_divs").set_value(["Sugar"]).run()
at.slider(key="f_thr").set_value(90).run()
at.text_input(key="f_search").set_value("nerds").run()
at.button[0].click().run()
ok, _ = same_kpis(at, expected(base))
check("Reset filters button brings back the full view", ok and at.slider(key="f_thr").value == 60
      and at.text_input(key="f_search").value == "")

#  5. other files
print("\n== 5. Loading other files ==")
tmp = Path(tempfile.mkdtemp())
if RAW:
    at = run(RAW)
    m = metrics(at)
    check("Raw file: same totals as the cleaned file", m.get("Total Sales") == "$141,783.63" and not at.exception)
    check("Raw file: 2,064 rows auto-fixed (the typo only)", m.get("Rows auto-fixed") == "2,064", m.get("Rows auto-fixed"))
    check("Raw file: sidebar lists the typo fix under Changes made",
          any("Product Name typo (2,064 rows)" in md.value for md in at.sidebar.markdown))
    raw = dq.read_raw(RAW.read_bytes())
    cl, rep = dq.clean(raw)
    check("Raw file: cleaned output is exactly the Day 1 cleaned CSV",
          cl.to_csv(index=False).encode() == CLEAN.read_bytes())

    bad = raw.copy()
    bad.loc[0, "Sales"] = ""
    bad.loc[1, "Cost"] = ""
    bad.loc[2, "Units"] = ""
    bad.loc[3, "Order Date"] = "2024-01-04"
    bad.loc[4, "Order Date"] = "4 Jan 2024"
    bad.loc[5, "City"] = ""
    bad.loc[6, "Ship Date"] = ""
    bad.loc[7, "Order Date"] = "banana"
    f = tmp / "damaged.csv"
    bad.to_csv(f, index=False)
    c2, r2 = dq.clean(dq.read_raw(f.read_bytes()))
    check("Damaged file: blank numbers worked out to the true values",
          (c2.loc[0, "Sales"], c2.loc[1, "Cost"], c2.loc[2, "Units"]) == (raw.loc[0, "Sales"], raw.loc[1, "Cost"], raw.loc[2, "Units"]))
    check("Damaged file: other date formats rewritten as DD-MM-YYYY",
          c2.loc[3, "Order Date"] == "04-01-2024" and c2.loc[4, "Order Date"] == "04-01-2024")
    check("Damaged file: blank text and blank date become Unknown",
          c2.loc[5, "City"] == "Unknown" and c2.loc[6, "Ship Date"] == "Unknown")
    check("Damaged file: unreadable date left as it is and flagged",
          c2.loc[7, "Order Date"] == "banana" and "Fail" in r2["checks"].set_index("Check").loc["Dates in DD-MM-YYYY", "Result"])
    check("Damaged file: no row or column added or dropped", c2.shape == raw.shape)
    at = run(f)
    check("Damaged file: dashboard still opens", not at.exception, str(at.exception))

    f2 = tmp / "missing_column.csv"
    raw.drop(columns=["Cost"]).to_csv(f2, index=False)
    at = run(f2)
    check("File missing a column: clear error message, no crash",
          not at.exception and any("missing columns" in e.value.lower() for e in at.error))

    f3 = tmp / "not_a_table.csv"
    f3.write_bytes(b"\x00\x01\x02 this is not a csv")
    at = run(f3)
    check("File that is not a CSV table: clear error message, no crash", not at.exception and len(at.error) > 0)
else:
    print("SKIP raw, damaged and wrong file checks: put 'Nassau Candy Distributor.csv' next to the app "
          "or in the folder above to run them.")

#  summary
passed = sum(ok for _, ok, _ in results)
print(f"\n{passed} of {len(results)} checks passed.")
os.environ.pop("NASSAU_DATA_FILE", None)
sys.exit(0 if passed == len(results) else 1)
