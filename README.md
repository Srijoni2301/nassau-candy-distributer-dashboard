# Nassau Candy Distributor: Profitability Dashboard

A Streamlit dashboard for the Product Line Profitability and Margin Performance Analysis.

## What is in the folder

| File | What it does |
|---|---|
| `Day 5 - Dashboard/app.py` | The dashboard (4 tabs, the sidebar filters and the Data Quality panel) |
| `Day 5 - Dashboard/data_quality.py` | Checks and cleans any file that is loaded, in memory only |
| `Day 5 - Dashboard/test_dashboard.py` | Automated checks (52 of them) |
| `Day 5 - Dashboard/requirements.txt` | The Python packages needed |
| `Nassau Candy Distributor - Cleaned.csv` | The data. Keep it next to app.py or in the folder above it |

## How to run it on your Mac

1. Open Terminal and go to the dashboard folder:
   `cd "/Users/srijoni/Important_Docs/Nassau Candy Distributer/Day 5 - Dashboard"`
2. Install the packages once (Python 3.10 or newer):
   `pip3 install -r requirements.txt`
3. Start the dashboard:
   `streamlit run app.py`
4. It opens in your browser at http://localhost:8501. Press Ctrl + C in Terminal to stop it.

To run the automated checks: `python3 test_dashboard.py`. The raw, damaged and wrong file checks need
`Nassau Candy Distributor.csv` (the raw file) next to app.py or in the folder above it. Without it they are skipped.

## The tabs

1. **Product Profitability Overview:** margin leaderboard, profit contribution and revenue share vs profit share.
2. **Division Performance:** revenue vs profit, margin by division and monthly margin with the volatility KPI.
3. **Cost vs Margin Diagnostics:** cost vs sales scatter coloured by the Day 4 action flag, and the margin risk table.
4. **Profit Concentration:** Pareto charts for revenue and profit, and dependency indicators.

The four KPI cards at the top show short numbers (like $141.8K). Hover over the question mark next to each
title to see the exact number.

## Data Quality panel (left sidebar)

Shows rows loaded, rows auto-fixed, columns (none dropped), checks passed or fixed, the changes made, any checks
that need a look, and the flagged items. It also has two buttons: Download cleaned CSV and Download change log
(every changed cell, before and after).

## Filters

- **Date range** (by Order Date, shown as DD-MM-YYYY)
- **Division**
- **Margin threshold:** products below it are marked in red. They are never hidden.
- **Product search:** part of a name, capitals do not matter
- **Reset filters** brings everything back to the full view.

## Rules the app follows

- It never changes the data file and never adds or drops a column or row.
- It applies only the approved fixes: the Scrumdiddlyumptious typo, other date formats rewritten as DD-MM-YYYY,
  blank text and dates filled with "Unknown", and blank numbers worked out from Sales = Gross Profit + Cost or
  the product's fixed price. Everything else is only flagged.
- Cut-offs from Days 2 to 4: high sales is 5% or more of revenue, high margin is 60% or more, and over-dependency
  is more than 25% of revenue or profit.
