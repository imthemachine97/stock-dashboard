"""Download recent headlines that could move Malaysian stocks or the USD/MYR
exchange rate, and write them to data/news-my.json for the Malaysia page.
Uses only the Python standard library.

Only the headline, link, source and time are kept - readers click through to the
publisher's site for the story. A headline is kept when its words (plus the
feed's own keyword tags) match one of the lists below:

  Stocks   - Bursa, listed companies on the watchlist, earnings, deals, fund flows
  USD/MYR  - the ringgit, Bank Negara and the Fed, rates, inflation, growth,
             trade, the budget, oil and palm oil, political-stability risk

Malaysian stories need a match. Foreign stories are kept only when they drive
the ringgit (the Fed, US data, the dollar, oil, China) and are marked Global.

To change the sources or keywords, edit the lists below."""

import html
import json
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_FILE = ROOT / "data" / "news-my.json"
TICKERS_FILE = ROOT / "tickers-my.txt"
PRICES_FILE = ROOT / "data" / "prices-my.json"
MAX_AGE_DAYS = 3
MAX_ITEMS = 60

FEEDS = [
    ("Malay Mail", "https://www.malaymail.com/feed/rss/money"),
    ("Free Malaysia Today", "https://www.freemalaysiatoday.com/category/business/feed/"),
    ("Malay Mail", "https://www.malaymail.com/feed/rss/malaysia"),
    ("Free Malaysia Today", "https://www.freemalaysiatoday.com/category/nation/feed/"),
]


def rx(pattern):
    # Patterns are written over several lines; join them (spaces inside phrases are kept).
    return re.compile(re.sub(r"\n\s*", "", pattern), re.I)


# Is the story about Malaysia at all?
MALAYSIA_RE = rx(r"""malaysia|ringgit|bursa|\bklci\b|kuala lumpur|\bkl\b|putrajaya|bank negara|\bbnm\b|
    petronas|\bepf\b|kwap|khazanah|airasia|anwar|penang|johor|selangor|sabah|sarawak|kelantan|
    terengganu|pahang|perak|kedah|melaka|negeri sembilan|perlis|labuan|local business""")

# Moves Bursa stocks.
STOCKS_RE = rx(r"""bursa|\bklci\b|\bfbm\b|blue.?chip|\bshares?\b|\bstocks?\b|\blisted\b|listing|\bipo\b|
    share offer|oversubscribed|earnings|quarterly|net profit|\bprofit|revenue|dividend|takeover|
    acquisition|acquire|merger|\bstake\b|privatis|rights issue|placement|contract win|bags? .*contract|
    foreign (funds?|investors?|selling|buying)|fund flows?|net (buy|sell)|data cent|semiconductor|
    \bgdp\b|economic growth|budget 2027|\bsst\b|subsid|tariff""")

# Moves the ringgit (USD/MYR).
FX_RE = rx(r"""ringgit|\bmyr\b|usd/?myr|\bdollar|greenback|bank negara|\bbnm\b|\bopr\b|interest rates?|
    rate (hike|cut)|\bfed\b|fomc|federal reserve|powell|treasur|\bbonds?\b|\bmgs\b|sukuk|(bond|treasury|mgs) yields?|
    inflation|\bcpi\b|\bgdp\b|economic growth|exports?\b|imports?\b|trade (surplus|deficit|data|balance)|
    current account|\bfdi\b|foreign direct|reserves|fiscal|deficit|budget 2027|sovereign|credit rating|
    moody|fitch|s&p global|tariff|crude|brent|oil price|opec|palm oil|\bcpo\b|\blng\b|ron95|
    fuel subsid|foreign (funds?|investors?|selling|buying)|fund flows?""")

# Political-stability news that markets react to.
RISK_RE = rx(r"""general election|snap (poll|election)|\bge1[67]\b|no.?confidence|confidence vote|
    reshuffle|unity government|government collapse|coalition (talks|rift|crisis|collapse)|
    finance minister|second finance minister|state of emergency""")

# For foreign stories: only what drives the ringgit.
GLOBAL_RE = rx(r"""\bfed\b|fomc|federal reserve|powell|payrolls?|jobs report|us jobs|loses jobs|
    us inflation|us cpi|treasur|\bdollar\b|crude|brent|oil prices?|opec|china'?s? (economy|growth|stimulus|exports)|
    yuan|palm oil|asian (stocks|markets|currencies)|emerging.?market|asean""")

SKIP_RE = rx(r"""\bkilled\b|\bdies\b|\bdied\b|\bdead\b|\bdeath|murder|\bcrash|accident|drown|\brape|
    robbery|\brobbed|\bstab|\bremand|\barrested\b|\bnabbed\b|\bdrugs?\b|\bcharged with\b|\bscam""")


def watchlist():
    """Map each watchlist stock to the names a headline might use for it."""
    names = {}
    labels = {}
    for line in TICKERS_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            symbol, _, label = line.partition(" ")
            labels[symbol.upper()] = label.strip()
    full = {}
    if PRICES_FILE.exists():
        for s in json.loads(PRICES_FILE.read_text(encoding="utf-8"))["stocks"]:
            full[s["symbol"]] = s["name"]
    for symbol, label in labels.items():
        alts = set()
        if label:
            alts.add(label)
        name = full.get(symbol, "")
        short = re.sub(r"\b(Berhad|Bhd|Group|Holdings|Corporation)\b", "", name).strip()
        if short:
            alts.add(short)
        alts |= EXTRA_NAMES.get(symbol, set())
        names[symbol] = sorted(alts, key=len, reverse=True)
    return names


# Other names headlines use for watchlist companies.
EXTRA_NAMES = {
    "5347.KL": {"TNB"},
    "5183.KL": {"PetChem", "Petronas Chemicals"},
    "4863.KL": {"Telekom", "TM Group"},
    "5819.KL": {"Hong Leong Bank"},
    "1961.KL": {"IOI Corp"},
}


def mentions(text, names):
    """Watchlist stocks named in the text, and the exact words used for them."""
    found, words = [], []
    for symbol, alts in names.items():
        for a in alts:
            # Short labels like "TM" must match in capitals; longer names in any case.
            flags = 0 if len(a) <= 3 else re.I
            m = re.search(r"\b" + re.escape(a) + r"\b", text, flags)
            if m:
                found.append(symbol)
                words.append(m.group(0))
                break
    return found, words


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return ET.fromstring(resp.read())


def text_of(item, tag):
    return re.sub(r"\s+", " ", (item.findtext(tag) or "")).strip()


CONTENT = "{http://purl.org/rss/1.0/modules/content/}encoded"
DATELINE_RE = re.compile(r"^[A-Z][A-Z .,'’-]+,\s+\w{3,9}\.?\s+\d{1,2}\s*[—–-]+\s*")
# Where a sentence may end: . ! or ? (maybe closing a quote) then a space and a capital, or the end.
SENTENCE_END_RE = re.compile(r"[.!?][\"”’']?(?=\s+[A-Z“\"‘'(]|$)")
ABBREVIATIONS = {"dr", "mr", "mrs", "ms", "bhd", "no", "st", "vs", "jan", "feb", "mar", "apr",
                 "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec", "u.s", "datuk", "tan sri"}


def first_sentence(text):
    """The first complete sentence (40-320 characters), or None."""
    for m in SENTENCE_END_RE.finditer(text):
        end = m.end()
        last_word = re.findall(r"[\w.]+$", text[:m.start()])
        if last_word and last_word[0].lower() in ABBREVIATIONS:
            continue
        if end < 40:
            continue
        return text[:end] if end <= 320 else None
    return None


def plain(fragment):
    text = re.sub(r"<[^>]+>", " ", html.unescape(fragment or ""))
    return re.sub(r"\s+", " ", text).strip()


def summary_of(item, title):
    """One-sentence summary from the publisher: the feed's description when it is a
    complete sentence (FMT writes these), otherwise the article's first sentence
    (Malay Mail). Returns "" when there is no clean sentence - the headline then
    stands alone."""
    for raw in (item.findtext("description"), item.findtext(CONTENT)):
        text = DATELINE_RE.sub("", plain(raw))
        # A cut-off text ("...rate hike decis...") is only usable up to its last full sentence.
        text = re.sub(r"\s*(\[…\]|…|\.{3})$", " <cut>", text)
        sentence = first_sentence(text)
        if not sentence or "<cut>" in sentence:
            continue
        sentence = sentence.strip()
        if sentence.lower().rstrip(".") != title.lower().rstrip("."):
            return sentence
    return ""


def keywords_of(item):
    # Malay Mail lists keywords in <dc:subject>; FMT uses <category>.
    subj = item.findtext("{http://purl.org/dc/elements/1.1/}subject") or ""
    cats = [c.text or "" for c in item.findall("category")]
    return " ".join([subj] + cats)


def classify(title, keywords, names):
    """Return (tags, stocks, is_global) or None if the story won't move the market."""
    hay = title + " " + keywords
    stocks, words = mentions(title, names)
    local = bool(MALAYSIA_RE.search(hay)) or bool(stocks)
    if not local and not GLOBAL_RE.search(title):
        return None
    # Feed keywords only help decide whether a story is Malaysian; relevance is judged on the headline.
    text = title
    tags = []
    if stocks or STOCKS_RE.search(text):
        tags.append("Stocks")
    if FX_RE.search(text) or (not local and GLOBAL_RE.search(title)):
        tags.append("USD/MYR")
    if RISK_RE.search(text):
        tags = ["Stocks", "USD/MYR"]
    if not tags:
        return None
    return tags, stocks, words, not local


def main():
    names = watchlist()
    cutoff = datetime.now(timezone.utc) - timedelta(days=MAX_AGE_DAYS)
    items, seen, failed = [], set(), []
    for source, url in FEEDS:
        try:
            root = fetch(url)
        except Exception as exc:  # keep going if one feed fails
            failed.append(source)
            print(f"FAIL  {url}: {exc}")
            continue
        kept = 0
        for it in root.iter("item"):
            title, link = text_of(it, "title"), text_of(it, "link")
            if not title or not link.startswith("https://") or link in seen:
                continue
            try:
                when = parsedate_to_datetime(text_of(it, "pubDate")).astimezone(timezone.utc)
            except Exception:
                continue
            if when < cutoff or SKIP_RE.search(title):
                continue
            result = classify(title, keywords_of(it), names)
            if not result:
                continue
            tags, stocks, words, is_global = result
            seen.add(link)
            items.append({"title": title, "summary": summary_of(it, title),
                          "link": link, "source": source,
                          "time": when.isoformat(timespec="minutes"),
                          "tags": tags, "stocks": stocks, "names": words, "global": is_global})
            kept += 1
        print(f"ok    {kept:3d} kept from {url}")
        time.sleep(0.5)

    if not items and failed:
        raise SystemExit("No headlines downloaded - leaving the old news-my.json in place.")

    items.sort(key=lambda i: i["time"], reverse=True)
    OUT_FILE.parent.mkdir(exist_ok=True)
    OUT_FILE.write_text(
        json.dumps({"updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "failed": failed, "items": items[:MAX_ITEMS]},
                   ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    print(f"Wrote {min(len(items), MAX_ITEMS)} headlines to {OUT_FILE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
