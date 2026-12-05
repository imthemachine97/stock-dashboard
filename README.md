# Stock Watchlist

A small dashboard of daily stock prices, hosted free on GitHub Pages.

Two pages: **US** (`index.html`) and **Malaysia** (`malaysia.html`, Bursa Malaysia stocks in RM).

- **Change the stocks:** edit `tickers.txt` (US page) or `tickers-my.txt` (Malaysia page), one symbol
  per line, then commit and push. Malaysian symbols are the Bursa stock code plus `.KL` (e.g. `1155.KL`),
  optionally followed by a short name to show (e.g. `1155.KL  MAYBANK`).
- **Refresh now:** on GitHub, open the **Actions** tab → **Update prices** → **Run workflow**.
- **Automatic updates:** every weekday after the Malaysian market closes and again after the US market closes.

Prices come from Yahoo Finance's public chart data, via `scripts/fetch_prices.py`
(Python standard library only, no API key). For information only, not investment advice.

## Run it on your computer

```
python scripts/fetch_prices.py
python -m http.server 8000
```

Then open http://localhost:8000.
