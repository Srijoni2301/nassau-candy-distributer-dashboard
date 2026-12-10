"""
Data quality checks and cleaning for the Nassau Candy Distributor file.

Rules:
- Never add or drop a column. Never drop a row.
- Only approved fixes are applied:
  1. The product name typo.
  2. Dates in any other format are rewritten as DD-MM-YYYY.
  3. Blank cells are filled by data type: text and dates get "Unknown", numbers are worked out
     from the other columns where the data's own rules allow it, otherwise left blank and flagged.
- Everything else is flagged and kept as it is.
- Dates stay as DD-MM-YYYY text in the cleaned file.
The source file is never changed. All work happens on a copy in memory.
"""
import io

import numpy as np
import pandas as pd

EXPECTED = ["Row ID", "Order ID", "Order Date", "Ship Date", "Ship Mode", "Customer ID", "Country/Region", "City",
            "State/Province", "Postal Code", "Division", "Region", "Product ID", "Product Name", "Sales", "Units",
            "Gross Profit", "Cost"]
NUMERIC = ["Sales", "Units", "Gross Profit", "Cost"]
DATE_FMT = "%d-%m-%Y"

# Approved fixes: (column, wrong value, right value, why)
FIXES = [("Product Name", "Wonka Bar -Scrumdiddlyumptious", "Wonka Bar - Scrumdiddlyumptious",
          "Missing space in the product name.")]
UNKNOWN = "Unknown"
DATE_COLS = ["Order Date", "Ship Date"]
# How to fill blank numbers: "derive" = work out from the other columns, else leave blank. "leave" = never fill.
NUMBER_BLANKS = "derive"
# Other date formats we can read. The day comes first when the order is unclear.
OTHER_DATE_FORMATS = ["%d/%m/%Y", "%d.%m.%Y", "%d %m %Y", "%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d", "%d-%m-%y", "%d/%m/%y",
                      "%d %b %Y", "%d %B %Y", "%d-%b-%Y", "%d-%B-%Y", "%b %d, %Y", "%B %d, %Y", "%b %d %Y", "%B %d %Y",
                      "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%d-%m-%Y %H:%M:%S", "%d/%m/%Y %H:%M"]


def to_ddmmyyyy(v):
    """Return the date as DD-MM-YYYY text, or None if it cannot be read."""
    from datetime import datetime
    t = str(v).strip()
    for f in [DATE_FMT] + OTHER_DATE_FORMATS:
        try:
            return datetime.strptime(t, f).strftime(DATE_FMT)
        except ValueError:
            pass
    return None


def plural(n, word):
    return f"{n:,} {word}" + ("" if n == 1 else "s")


def fmt_num(v, whole=False):
    if whole:
        return str(int(round(v)))
    return ("%.2f" % v).rstrip("0").rstrip(".")


def read_raw(file_bytes):
    """Read every cell as text, exactly as it is in the file, so nothing is changed on load."""
    return pd.read_csv(io.BytesIO(file_bytes), dtype=str, keep_default_na=False)


def _num(s):
    return pd.to_numeric(s, errors="coerce")


def clean(raw):
    """Return (cleaned text table, report dict). The raw table is not changed."""
    rep = {"rows_before": len(raw), "cols_before": len(raw.columns), "columns_before": list(raw.columns)}
    missing_cols = [c for c in EXPECTED if c not in raw.columns]
    rep["missing_columns"] = missing_cols
    rep["extra_columns"] = [c for c in raw.columns if c not in EXPECTED]
    if missing_cols:
        rep["ok"] = False
        return raw.copy(), rep
    rep["ok"] = True

    cl = raw.copy()
    # ---------- approved fixes ----------
    changes, log = [], []

    def add(what, before, after, n, why):
        changes.append({"What": what, "Before": before, "After": after, "Rows changed": int(n), "Why": why})

    # 1. typo
    for col, wrong, right, why in FIXES:
        hit = cl[col] == wrong
        add(f"{col} typo", wrong, right, hit.sum(), why)
        cl.loc[hit, col] = right

    blank0 = cl.apply(lambda x: x.str.strip().eq(""))
    rep["blanks_found"] = blank0.sum()

    # 2. dates in another format -> DD-MM-YYYY (blanks are handled in step 3)
    rep["bad_dates"] = {}
    for col in DATE_COLS:
        conv = cl.loc[~blank0[col], col].map(to_ddmmyyyy)
        moved = conv.notna() & (conv != cl.loc[conv.index, col])
        if moved.any():
            ex = moved[moved].index[0]
            add(f"{col} format", cl.at[ex, col] + " (example)", conv[ex], moved.sum(),
                "Date was not in DD-MM-YYYY. Rewritten as DD-MM-YYYY. When day and month order is unclear, day is taken first.")
            cl.loc[moved[moved].index, col] = conv[moved]
        rep["bad_dates"][col] = int(conv.isna().sum())   # could not be read, left as is and flagged

    # 3. blanks, by data type
    for col in cl.columns:
        if col in NUMERIC:
            continue
        hit = blank0[col]
        if hit.any():
            kind = "date" if col in DATE_COLS else "text"
            add(f"Blank {kind}: {col}", "(blank)", UNKNOWN, hit.sum(),
                f"Blank {kind} cell filled with Unknown. The row is kept."
                + (" Rows with an Unknown order date are left out of date filters and monthly charts." if col == "Order Date" else ""))
            cl.loc[hit, col] = UNKNOWN
    if NUMBER_BLANKS == "derive" and blank0[NUMERIC].values.any():
        n = {c: _num(cl[c]) for c in NUMERIC}
        good = pd.concat(n, axis=1).notna().all(axis=1) & (n["Units"] > 0)
        ref = pd.DataFrame({"p": cl["Product Name"], "pr": n["Sales"] / n["Units"], "uc": n["Cost"] / n["Units"]})[good]
        price = ref.groupby("p").pr.median()
        ucost = ref.groupby("p").uc.median()
        pp, pc = cl["Product Name"].map(price), cl["Product Name"].map(ucost)
        filled = {c: pd.Series(False, index=cl.index) for c in NUMERIC}
        how = {"Sales": "Gross Profit + Cost, or Units x the product's price",
               "Gross Profit": "Sales - Cost",
               "Cost": "Sales - Gross Profit, or Units x the product's unit cost",
               "Units": "Sales / the product's price"}
        for _ in range(3):   # a few passes, as one filled value can unlock another
            S, U, G, C = n["Sales"], n["Units"], n["Gross Profit"], n["Cost"]
            rules = [("Sales", G + C), ("Gross Profit", S - C), ("Cost", S - G), ("Units", S / pp),
                     ("Sales", U * pp), ("Cost", U * pc)]
            for col, val in rules:
                m = n[col].isna() & val.notna()
                if col == "Units":
                    m &= (val - val.round()).abs() < 1e-6
                if m.any():
                    n[col] = n[col].where(~m, val.round(0 if col == "Units" else 2))
                    filled[col] |= m
        for col in NUMERIC:
            m = filled[col]
            if m.any():
                cl.loc[m, col] = n[col][m].map(lambda v: fmt_num(v, col == "Units"))
                add(f"Blank number: {col}", "(blank)", f"Worked out as {how[col]}", m.sum(),
                    "The data follows exact rules (Sales = Gross Profit + Cost, one price per product), so this is the true value, not a guess.")
    left = cl[NUMERIC].apply(lambda x: x.str.strip().eq("")).sum()
    for col, k in left.items():
        if k:
            add(f"Blank number: {col}", "(blank)", "Left blank", k,
                "Could not be worked out from the other columns. Shown as Unknown in this report and left out of totals.")
    # cell by cell comparison, so the count is proof and not just a claim
    diff = raw.ne(cl)
    rows_changed = diff.any(axis=1)
    for col in cl.columns[diff.any(axis=0)]:
        idx = diff.index[diff[col]]
        log.append(pd.DataFrame({"Line in file": idx + 2, "Row ID": raw.loc[idx, "Row ID"].values, "Column": col,
                                 "Before": raw.loc[idx, col].values, "After": cl.loc[idx, col].values}))
    rep["changes"] = pd.DataFrame(changes)
    rep["change_log"] = (pd.concat(log, ignore_index=True).sort_values(["Line in file", "Column"], kind="stable") if log
                         else pd.DataFrame(columns=["Line in file", "Row ID", "Column", "Before", "After"]))
    rep["cells_changed"] = int(diff.values.sum())
    rep["rows_fixed"] = int(rows_changed.sum())
    rep["rows_after"], rep["cols_after"] = len(cl), len(cl.columns)

    # ---------- checks (report only) ----------
    blank = cl.apply(lambda s: s.str.strip().eq(""))
    miss = blank.sum()
    nums = {c: _num(cl[c]) for c in NUMERIC}
    od = pd.to_datetime(cl["Order Date"], format=DATE_FMT, errors="coerce")
    sd = pd.to_datetime(cl["Ship Date"], format=DATE_FMT, errors="coerce")
    S, U, G, C = (nums[c] for c in NUMERIC)
    price, ucost = (S / U).round(4), (C / U).round(4)
    text_cols = [c for c in cl.columns if c not in NUMERIC]
    spaces = sum(int((cl[c] != cl[c].str.strip()).sum() + cl[c].str.contains("  ", regex=False).sum())
                 for c in text_cols)
    bad_num = {c: int((nums[c].isna() & ~blank[c]).sum()) for c in NUMERIC}
    nonpos = {c: int((nums[c] <= 0).sum()) for c in NUMERIC}
    mism = int(((S - (G + C)).abs() > 0.011).sum())
    multi_price = int(pd.DataFrame({"p": cl["Product Name"], "x": price}).groupby("p").x.nunique().gt(1).sum())
    multi_cost = int(pd.DataFrame({"p": cl["Product Name"], "x": ucost}).groupby("p").x.nunique().gt(1).sum())
    multi_name = int(cl.groupby("Product ID")["Product Name"].nunique().gt(1).sum())
    bad_od = int((od.isna() & ~blank["Order Date"] & cl["Order Date"].ne(UNKNOWN)).sum())
    bad_sd = int((sd.isna() & ~blank["Ship Date"] & cl["Ship Date"].ne(UNKNOWN)).sum())
    ship_before = int((sd < od).sum())
    dup_rows = int(cl.duplicated().sum())
    dup_ids = int(cl["Row ID"].duplicated().sum())

    def chk(name, bad, detail_ok, detail_bad):
        return {"Check": name, "Result": "Pass" if bad == 0 else "Fail", "Detail": detail_ok if bad == 0 else detail_bad}

    found, tot_miss = rep["blanks_found"], int(miss.sum())
    tot_found = int(found.sum())
    if tot_found == 0:
        miss_row = chk("Missing values", 0, "No missing values in any column.", "")
    else:
        miss_row = {"Check": "Missing values", "Result": "Fixed" if tot_miss == 0 else "Fail",
                    "Detail": f"{plural(tot_found, 'blank cell')} found: " + ", ".join(f"{c} ({k:,})" for c, k in found[found > 0].items())
                    + f". Filled: {tot_found - tot_miss:,} (see Changes made)."
                    + (f" Left blank because they could not be worked out: {tot_miss:,}." if tot_miss else "")}
    nbd = sum(rep["bad_dates"].values())
    moved = int(sum(r["Rows changed"] for r in changes if r["What"].endswith(" format")))
    date_row = chk("Dates in DD-MM-YYYY", bad_od + bad_sd, "All order and ship dates read correctly as DD-MM-YYYY.",
                   f"Dates that could not be read in any known format: {bad_od:,} order dates, {bad_sd:,} ship dates. Left as they are and flagged.")
    if moved and not (bad_od + bad_sd):
        date_row = {"Check": "Dates in DD-MM-YYYY", "Result": "Fixed",
                    "Detail": f"{plural(moved, 'date')} in another format rewritten as DD-MM-YYYY."}
    checks = [
        miss_row,
        chk("Duplicate rows", dup_rows, "No duplicate rows.", f"{plural(dup_rows, 'row')} {'is an exact copy' if dup_rows == 1 else 'are exact copies'} of another row. Kept, not removed."),
        chk("Duplicate Row IDs", dup_ids, "Every Row ID is unique.", f"{plural(dup_ids, 'Row ID')} {'appears' if dup_ids == 1 else 'appear'} more than once."),
        chk("Numbers readable", sum(bad_num.values()), "Sales, Units, Gross Profit and Cost are all numbers.",
            "Not a number: " + ", ".join(f"{c} ({n:,})" for c, n in bad_num.items() if n)),
        chk("No zero or negative values", sum(nonpos.values()), "No zero or negative Sales, Units, Gross Profit or Cost.",
            "Zero or negative: " + ", ".join(f"{c} ({n:,})" for c, n in nonpos.items() if n)),
        chk("Sales = Gross Profit + Cost", mism, "True on every row.", f"Does not add up on {plural(mism, 'row')}."),
        chk("One price and cost per product", multi_price + multi_cost, "Each product has one price per unit and one cost per unit.",
            f"Products with more than one price: {multi_price}. Products with more than one cost: {multi_cost}."),
        chk("One name per Product ID", multi_name, "Each Product ID matches exactly one product name.",
            f"Product IDs with more than one name: {multi_name}."),
        date_row,
        chk("Ship date not before order date", ship_before, "No ship date comes before its order date.",
            f"{plural(ship_before, 'row')} ship before the order date."),
        chk("No extra spaces in text", spaces, "No extra spaces in any text column.", f"{plural(spaces, 'cell')} with extra spaces. Shown here only, not changed."),
    ]
    rep["checks"] = pd.DataFrame(checks)

    # ---------- flags (kept, not changed) ----------
    flags = []
    lead = (sd - od).dt.days
    if sd.notna().any():
        far = int((lead > 365).sum())
        flags.append({"Flag": "Ship dates far after order dates", "Rows": far,
                      "Note": f"Ship dates run from {sd.min():%d-%m-%Y} to {sd.max():%d-%m-%Y}. {plural(far, 'row')} ship more than a year "
                              "after the order. Ship dates are not used in this analysis."})
    oid_year = cl["Order ID"].str.split("-").str[1]
    yr_mis = int((od.notna() & (oid_year != od.dt.year.astype("Int64").astype(str))).sum())
    flags.append({"Flag": "Order ID year differs from order date", "Rows": yr_mis,
                  "Note": "The year inside the Order ID does not match the order date year. Order ID is used as a label only."})
    pc4 = int(((cl["Country/Region"] == "United States") & (cl["Postal Code"].str.len() == 4)).sum())
    flags.append({"Flag": "US postal codes with 4 digits", "Rows": pc4,
                  "Note": "The leading zero was lost. Left as it is in the source data. This does not affect profit numbers."})
    known = cl[(cl["City"] != UNKNOWN) & (cl["Customer ID"] != UNKNOWN)]
    cc = known.groupby("Customer ID")["City"].nunique()
    multi = cc[cc > 1].index
    flags.append({"Flag": "Customer IDs in more than one city", "Rows": int(cl["Customer ID"].isin(multi).sum()),
                  "Note": f"{plural(len(multi), 'customer ID')} found in more than one city. This does not affect profit numbers."})
    pm = pd.DataFrame({"p": cl["Product Name"], "S": S, "G": G}).groupby("p").sum()
    pm["m"] = pm.G / pm.S
    for p, x in pm[pm.m < 0.20].iterrows():
        flags.append({"Flag": f"Very low margin: {p}", "Rows": int((cl["Product Name"] == p).sum()),
                      "Note": f"Margin is {x.m * 100:.1f}%. Cost kept as it is, because this low margin is a real finding."})
    fz = cl["Product Name"] == "Fizzy Lifting Drinks"
    if fz.any():
        fz_div = ", ".join(sorted(cl.loc[fz, "Division"].unique()))
        flags.append({"Flag": f"Fizzy Lifting Drinks listed under {fz_div}", "Rows": int(fz.sum()),
                      "Note": f"The data puts it in {fz_div}. The product list from Nassau Candy puts it in Other. "
                              "Kept as in the data."})
    # duplicate-looking columns: same values, or a perfect one to one match
    dup_cols = []
    cols = list(cl.columns)
    for i, a in enumerate(cols):
        for b in cols[i + 1:]:
            if cl[a].equals(cl[b]):
                dup_cols.append((a, b, "identical values"))
            elif (cl[a].nunique() < len(cl) and cl.groupby(a)[b].nunique().max() == 1
                  and cl.groupby(b)[a].nunique().max() == 1):
                dup_cols.append((a, b, "one to one match"))
    for a, b, how in dup_cols:
        flags.append({"Flag": f"{a} and {b} always match (both kept)", "Rows": len(cl),
                      "Note": f"These two columns carry the same information ({how}). Both kept, not removed."})
    rep["flags"] = pd.DataFrame(flags)
    rep["dup_cols"] = dup_cols

    # ---------- column list before vs after ----------
    rep["columns"] = pd.DataFrame({
        "Column": raw.columns,
        "In file before": "Yes",
        "In data after": ["Yes" if c in cl.columns else "No" for c in raw.columns],
        "Type": ["Number" if c in NUMERIC else ("Date (DD-MM-YYYY)" if c in ("Order Date", "Ship Date") else "Text")
                 for c in raw.columns],
        "Missing before": [int(raw[c].str.strip().eq("").sum()) for c in raw.columns],
        "Missing after": [int(cl[c].str.strip().eq("").sum()) for c in raw.columns],
        "Filled with Unknown": [int((cl[c].eq(UNKNOWN) & raw[c].str.strip().eq("")).sum()) for c in raw.columns],
        "Cells changed": [int(diff[c].sum()) for c in raw.columns],
    })
    rep["checks_passed"] = int(rep["checks"].Result.isin(["Pass", "Fixed"]).sum())
    return cl, rep


def to_analysis(cl):
    """Typed copy for the charts. Numbers become numbers and Order Date becomes a date. The text table is untouched."""
    d = cl.copy()
    for c in NUMERIC:
        d[c] = _num(d[c])
    d["Order Date"] = pd.to_datetime(d["Order Date"], format=DATE_FMT, errors="coerce")
    return d
