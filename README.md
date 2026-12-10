# Nassau Candy Distributor: Product Line Profitability and Margin Performance Dashboard

An interactive Streamlit dashboard that shows which products and divisions make money for Nassau Candy Distributor, where margins are weak, and how much the business depends on a few products and regions.

## Project Links

- **GitHub repository:** https://github.com/Srijoni2301/nassau-candy-distributer-dashboard 
- **Research paper and executive summary:** https://drive.google.com/drive/folders/1lAASuN9zIoSC5i5yLj0G85aDQKcYx--R?usp=sharing
- **Live dashboard:** https://candy-distributer-dashboard.streamlit.app/ 
- **Explanation video:** (link to be added)
- **Feedback video:** https://youtu.be/ywXBZ8XaR-8 

## About the project

Nassau Candy Distributor sells 15 candy products in three divisions (Chocolate, Sugar and Other) across the United States and Canada. This project looks at order data from 02-01-2024 to 31-12-2025 (10,194 order lines) to answer simple questions:

- Which products bring the most profit, and which have weak margins?
- How do the divisions compare, and how steady are their margins month by month?
- How much of the revenue and profit comes from just a few products, regions or states?
- Which products need a price review, a cost review or a review of whether to keep them?

## Key findings

- Total sales are $141,783.63 and gross profit is $93,442.80, so the company margin is 65.9%.
- The five Wonka Bars bring about 93% of all revenue. 5 of the 15 products make up 80% of both revenue and profit.
- Chocolate (67.4%) and Sugar (66.6%) have healthy margins. Other has a weak margin (44.8%).
- Chocolate margins are very steady month to month. Sugar and Other move a lot.
- Kazookles has a margin of only 7.7% and is flagged for a discontinuation review.
- Lickable Wallpaper sells well but has a 50% margin. It would need a price rise of about 47% to reach the company margin.
- The Pacific (32.7% of revenue) and Atlantic (29.1%) regions are each above the 25% dependency limit.

## Dashboard features

### Filters (left sidebar)

- **Date range:** filters by order date. Dates are shown as DD-MM-YYYY.
- **Division:** pick one or more divisions.
- **Margin threshold:** products below this margin are marked in red on every tab. They are never hidden.
- **Product search:** type part of a product name. Capital letters do not matter.
- **Reset filters:** brings back the full view.

### Summary cards

Total Sales, Gross Profit, Gross Margin % and Units Sold. The cards show short numbers (like $141.8K). Hover over the question mark next to each title to see the exact number.

### Tabs

1. **Product Profitability Overview:** margin leaderboard, profit contribution by product, and revenue share vs profit share.
2. **Division Performance:** revenue vs profit by division, margin by division against the company margin, and monthly margin with a volatility rating (Stable, Moderate or High).
3. **Cost vs Margin Diagnostics:** cost vs sales chart coloured by action flag, and a margin risk table that gives each product an action and a reason.
4. **Profit Concentration:** Pareto charts for revenue and profit, and dependency indicators for products, regions and states.

### Data Quality panel (left sidebar)

Every file that is loaded is checked and cleaned in memory. The panel starts closed so the filters stay in view; click it to open it. It shows the rows loaded, rows fixed, columns (none dropped), checks passed, the changes made and the items that were flagged but kept. It has two buttons: **Download cleaned CSV** and **Download change log** (every changed cell, before and after).

You can also upload your own CSV with the same columns, including the raw file.

## How the numbers are worked out

- **Gross Margin %** = Gross Profit / Sales
- **Profit per Unit** = Gross Profit / Units
- **Revenue share** and **profit share** = a product's sales or profit / the total
- **High sales** means 5% or more of total revenue. **High margin** means 60% or more.
- **Over-dependency** means one product, region or state brings more than 25% of revenue or profit.
- **Volatility** is the standard deviation of a division's monthly margin: Stable under 2 points, Moderate 2 to 5, High above 5.
- **Action flags:**
  - Discontinuation review: margin under 20% and under 1% of revenue
  - Repricing review: margin under 60% and 1% or more of revenue (low priority if under 1% of revenue)
  - Cost renegotiation: margin of 60% or more but under the company margin
  - Keep and protect: margin at or above the company margin

## Data cleaning rules

The app never changes the data file and never adds or removes a row or column. It only applies these fixes, in memory:

- The product name "Wonka Bar -Scrumdiddlyumptious" is corrected to "Wonka Bar - Scrumdiddlyumptious".
- Dates in any other format are rewritten as DD-MM-YYYY.
- Blank text and blank dates become "Unknown".
- Blank numbers are worked out from Sales = Gross Profit + Cost or from the product's fixed price. If that is not possible, they are left blank and flagged.

Everything else that looks odd is only flagged, not changed. For example, ship dates fall between 2026 and 2030 and are not used, and some US postal codes have lost their leading zero.

## Files

| File | What it does |
|---|---|
| `app.py` | The dashboard |
| `data_quality.py` | Checks and cleans the data in memory |
| `test_dashboard.py` | Automated checks of every filter, the numbers and odd files |
| `requirements.txt` | The Python packages needed |
| `Nassau Candy Distributor - Cleaned.csv` | The cleaned data used by the dashboard |

## How to run it on your own computer

You need Python 3.10 or newer.

1. Download or clone this repository:
   ```
   git clone <repository link>
   cd <repository folder>
   ```
2. (Optional) Create and turn on a virtual environment:
   ```
   python3 -m venv venv
   source venv/bin/activate        # on Windows: venv\Scripts\activate
   ```
3. Install the packages:
   ```
   pip install -r requirements.txt
   ```
4. Start the dashboard:
   ```
   streamlit run app.py
   ```
5. It opens in your browser at http://localhost:8501. Press Ctrl + C in the terminal to stop it.

To run the automated checks:

```
python test_dashboard.py
```

The checks for the raw, damaged and wrong files need the raw file `Nassau Candy Distributor.csv` next to `app.py`. Without it, those checks are skipped.

## Limitations

- Ship dates in the data look unreal (2026 to 2030), so shipping and delivery times are not analysed.
- Each product has one fixed price and one fixed cost in the data, so a product's margin never changes. Monthly changes in a division's margin come only from the mix of products sold.
- The Sugar and Other divisions are small, so a few orders can move their monthly margin a lot.

## Built with

Python, pandas, NumPy, Plotly and Streamlit.
