# SmartInvest – Stock Portfolio Tracker

**SmartInvest** is a full-stack stock portfolio management web application built with **Python**, **Flask**, **SQLite**, **Jinja2**, and **Chart.js**. Created as Project #2 for the **CodeAlpha Python Programming Internship**, it combines deterministic backend financial calculations with persistent SQLite storage and an institutional fintech interface.

---

## Features

- **Landing Page (`/`):** Clean product introduction with direct navigation to the live workspace.
- **Database-Driven Dashboard (`/dashboard`):** Displays Total Investment, Current Portfolio Value, Total Profit/Loss (`₹` and `%`), Number of Stocks, interactive Chart.js visualizations, Investment Overview table, and recent transaction history—all computed strictly from `smartinvest.db`.
- **Portfolio Management (`/portfolio` & `/add-stock`):**
  - Predefined sample reference stock catalog (`AAPL`, `TSLA`, `GOOGL`, `MSFT`, `AMZN`, `NVDA`, `META`) with automatic sample price population on selection.
  - Full support for custom stock symbols and manual price updates.
  - Duplicate symbol protection, search, sorting, inline price updates, and holding deletion.
- **Stock Details (`/stock/<id>`):** Holding-level breakdown showing portfolio weight, cost basis, current valuation, P&L indicators, position editor, and symbol-specific SQLite transaction audit trail.
- **Interactive Charts (Chart.js):**
  1. Investment vs. Current Value Bar Chart
  2. Portfolio Distribution Doughnut Chart
  3. Profit/Loss Bar Chart (green for gains, red for losses)
- **CSV Export (`/export-csv`):** Downloads `smartinvest_portfolio.csv` with Stock Name, Symbol, Quantity, Purchase Price, Current Price, Total Investment, Current Value, and Profit/Loss.
- **Security Best Practices:** Parameterized SQLite queries, backend input validation, CSRF protection (`Flask-WTF`), open-redirect guards, CSV formula-injection sanitization, and runtime secret-key management without hardcoded secrets.

---

## Sample Stock Prices Disclaimer

SmartInvest includes a hardcoded reference catalog for demonstration purposes only:

```python
STOCK_PRICES = {
    "AAPL": 180,
    "TSLA": 250,
    "GOOGL": 140,
    "MSFT": 420,
    "AMZN": 190,
    "NVDA": 130,
    "META": 500,
}
```

> **Note:** These values are sample demonstration prices and **not** real-time market quotes. Users can freely edit current prices when adding or updating holdings.

---

## Financial Calculations

All calculations are implemented in Python (`calculations.py`):

- **Total Investment** = `Purchase Price × Quantity`
- **Current Portfolio Value** = `Current Price × Quantity`
- **Profit / Loss** = `Current Portfolio Value − Total Investment`
- **Profit / Loss Percentage** = `(Profit/Loss ÷ Total Investment) × 100` (safely returns `0.00%` if Total Investment is zero)

All monetary figures use `₹` formatting.

---

## Project Structure

```text
smart-invest/
├── app.py                  # Flask application factory, routes, CSRF & validation
├── database.py             # Parameterized SQLite schema & CRUD helpers
├── calculations.py         # Financial formulas, sample prices & ₹ formatters
├── requirements.txt        # Python dependencies
├── README.md               # Project documentation
├── .gitignore              # Git exclusion rules
├── smartinvest.db          # SQLite database (auto-initialized on startup)
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── dashboard.html
│   ├── portfolio.html
│   ├── add_stock.html
│   ├── stock_details.html
│   ├── about.html
│   └── error.html
├── static/
│   ├── css/
│   │   └── style.css
│   ├── js/
│   │   └── script.js
│   └── images/
│       └── logo.svg
└── tests/
    └── test_app.py         # Automated pytest suite
```

---

## Installation & Running Locally

### 1. Prerequisites
- Python 3.10 or newer (tested on Python 3.13)
- `pip`

### 2. Setup in Terminal / VS Code / Antigravity
Open the `smart-invest` folder in VS Code or Antigravity, open the integrated terminal, and run:

```bash
# Create and activate a virtual environment (recommended)
python -m venv .venv

# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Run the Application
```bash
python app.py
```
Then open your browser to:
`http://127.0.0.1:5000`

*(Optional: Set `SECRET_KEY` and `FLASK_DEBUG=1` environment variables during local development. If `SECRET_KEY` is not set, SmartInvest generates and stores a local key in the gitignored `instance/.secret_key` file.)*

---

## Testing

### Automated Test Suite
Install `pytest` if not already installed and run:

```bash
pip install pytest
pytest -v
```

### Manual Verification Checklist
1. Visit `/` and click **Get Started** to open `/dashboard`.
2. Verify empty-state dashboard shows `₹0.00` totals and no fake statistics.
3. Open `/add-stock`, select `AAPL` from the quick-select dropdown, confirm `₹180.00` auto-fills, enter quantity `10` and purchase price `150`, and save.
4. Add additional holdings (`MSFT`, `TSLA`) and verify dashboard KPIs, charts, and recent transactions update from SQLite.
5. Update a stock's current price inline on `/portfolio` or on `/stock/<id>` and verify recalculated Profit/Loss and transaction log.
6. Test invalid inputs (negative quantity, negative purchase price, duplicate symbol) and confirm validation messages appear without crashing.
7. Click **Export CSV** (`/export-csv`) and inspect `smartinvest_portfolio.csv`.
8. Restart `python app.py` and confirm all saved stocks and transactions persist.

---

## GitHub Upload Instructions

```bash
cd smart-invest
git init
git add .
git commit -m "Build SmartInvest Stock Portfolio Tracker (Flask + SQLite + Chart.js)"
git branch -M main
git remote add origin https://github.com/<your-username>/smartinvest-portfolio-tracker.git
git push -u origin main
```

Make sure `.gitignore` is committed so `__pycache__/`, `.venv/`, `instance/`, and local test artifacts are excluded.
