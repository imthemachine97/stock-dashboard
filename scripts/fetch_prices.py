"""Download one year of daily closing prices for every ticker in each list below
and write them to that list's JSON file. Uses only the Python standard library.

    tickers.txt     -> data/prices.json      (main page, index.html)
    tickers-my.txt  -> data/prices-my.json   (Malaysia page, malaysia.html)"""

import json
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LISTS = [
    (ROOT / "tickers.txt", ROOT / "data" / "prices.json"),
    (ROOT / "tickers-my.txt", ROOT / "data" / "prices-my.json"),
]
URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=1y&interval=1d"


def read_tickers(path):
    """Each line: SYMBOL, optionally followed by a short display name."""
    tickers = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        symbol, _, label = line.partition(" ")
        symbol = symbol.upper()
        if symbol not in tickers:
            tickers[symbol] = label.strip() or None
    return tickers


def fetch(symbol, label=None):
    req = urllib.request.Request(
        URL.format(symbol=symbol), headers={"User-Agent": "Mozilla/5.0"}
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.load(resp)
    result = payload["chart"]["result"][0]
    meta = result["meta"]
    closes = result["indicators"]["quote"][0]["close"]
    prices = []
    for ts, close in zip(result.get("timestamp", []), closes):
        if close is None:
            continue
        day = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")
        if prices and prices[-1][0] == day:
            prices[-1][1] = round(close, 4)
        else:
            prices.append([day, round(close, 4)])
    stock = {
        "symbol": symbol,
        "name": meta.get("longName") or meta.get("shortName") or symbol,
        "currency": meta.get("currency", "USD"),
        "prices": prices,
    }
    if label:
        stock["label"] = label
    return stock


def update(tickers_file, out_file):
    if not tickers_file.exists():
        print(f"skip  {tickers_file.name} (not found)")
        return False
    stocks, failed = [], []
    for symbol, label in read_tickers(tickers_file).items():
        try:
            stocks.append(fetch(symbol, label))
            print(f"ok    {symbol}")
        except Exception as exc:  # keep going if one ticker fails
            failed.append(symbol)
            print(f"FAIL  {symbol}: {exc}")
        time.sleep(0.5)

    if not stocks:
        print(f"No data downloaded - leaving the old {out_file.name} in place.")
        return False

    out_file.parent.mkdir(exist_ok=True)
    out_file.write_text(
        json.dumps(
            {
                "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "failed": failed,
                "stocks": stocks,
            },
            separators=(",", ":"),
        ),
        encoding="utf-8",
    )
    print(f"Wrote {len(stocks)} tickers to {out_file.relative_to(ROOT)}")
    return True


def main():
    results = [update(tickers_file, out_file) for tickers_file, out_file in LISTS]
    if not any(results):
        raise SystemExit("No data downloaded for any list.")


if __name__ == "__main__":
    main()
