# Official index constituent lists

Drop these three CSV files here (file names are exact):

| File | What | Where to get it |
|---|---|---|
| `nifty50.csv` | NIFTY 50 constituents | NSE Indices, "NIFTY 50" constituents CSV |
| `niftynext50.csv` | NIFTY NEXT 50 constituents | NSE Indices, "NIFTY NEXT 50" constituents CSV |
| `sp500.csv` | S&P 500 constituents | S&P Dow Jones Indices, or any CSV with a `Symbol` column |

Rules:
- The only required column is `Symbol` (also accepted: `Ticker`). Other columns are ignored.
- NSE symbols are used as given and get `.NS` appended (e.g. `RELIANCE` -> `RELIANCE.NS`).
- US symbols with a dot are converted to Yahoo's format (`BRK.B` -> `BRK-B`).
- If a file is missing, unreadable or has no Symbol column, VERACITY logs a warning and falls back to the bundled best-effort list for that index.
- If a file has an unexpected number of rows (Nifty: 45-55, S&P 500: 480-510) it is still used but a warning is logged.
- Override the folder with `UNIVERSE_DIR` in `.env`.
- Changing a file invalidates the cached universe automatically (the cache is keyed on the symbol list).
