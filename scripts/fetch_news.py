"""Download recent Malaysian news headlines from public RSS feeds and write them
to data/news-my.json for the Malaysia page. Uses only the Python standard library.

Only the headline, link, source and time are kept - readers click through to the
publisher's site for the story. Business stories are kept only when they are
about Malaysia (Wall Street, Nvidia and so on are left out). Each headline is tagged Economy and/or Politics
by keyword; anything else Malaysia-specific is tagged Nation. Crime and accident
stories are left out.

To change the sources or keywords, edit the lists below."""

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
MAX_AGE_DAYS = 3
MAX_ITEMS = 80

# (source name, feed URL, topic every item from this feed gets)
FEEDS = [
    ("Malay Mail", "https://www.malaymail.com/feed/rss/money", "Economy"),
    ("Free Malaysia Today", "https://www.freemalaysiatoday.com/category/business/feed/", "Economy"),
    ("Malay Mail", "https://www.malaymail.com/feed/rss/malaysia", None),
    ("Free Malaysia Today", "https://www.freemalaysiatoday.com/category/nation/feed/", None),
]

ECONOMY = r"""ringgit|bank negara|\bbnm\b|\bopr\b|interest rate|\bgdp\b|inflation|budget|\btax|\bsst\b|subsid|
    tariff|trade|export|import|invest|\bfdi\b|bursa|\bklci\b|\bepf\b|kwap|pension|petrol|ron95|diesel|fuel|
    petronas|economy|economic|fiscal|\bdebt\b|wage|salar|\bjobs?\b|unemploy|property|housing|\bprice|
    \bcost\b|ecrl|\brts\b|infrastructure|semiconductor|data cent|palm oil|\bcpo\b|manufactur|tourism|
    airline|\bbank|\bbonds?\b|sukuk|revenue|profit|earnings|ipo|\bgst\b|electricity|tariff|\btnb\b"""
POLITICS = r"""anwar|prime minister|\bpm\b|\bdpm\b|zahid|deputy minister|minister|cabinet|parliament|dewan|senat|
    election|\bpolls?\b|by-election|\bge1\d\b|\bpas\b|umno|\bpkr\b|\bdap\b|bersatu|amanah|\bmuda\b|
    pakatan|perikatan|barisan|\bgps\b|\bgrs\b|\bph\b|\bbn\b|\bpn\b|coalition|govt|government|
    \bmb\b|menteri besar|chief minister|state assembly|assemblyman|\brep\b|seat|agong|sultan|
    \bmacc\b|corruption|graft|policy|bill\b|\bact\b|amendment|diplomat|asean|foreign minister|
    singapore|boundary|maritime"""
# A business story is kept only if it matches this (i.e. it is about Malaysia).
MALAYSIA = r"""malaysia|ringgit|bursa|\bklci\b|kuala lumpur|\bkl\b|putrajaya|bank negara|\bbnm\b|
    petronas|\bepf\b|kwap|khazanah|airasia|maybank|cimb|tenaga|\btnb\b|\becrl\b|\bsst\b|anwar|
    penang|johor|selangor|sabah|sarawak|sibu|kuching|kelantan|terengganu|pahang|perak|ipoh|kedah|
    melaka|malacca|negeri sembilan|perlis|labuan|local business"""
SKIP = r"""\bkilled\b|\bdies\b|\bdied\b|\bdead\b|\bdeath|murder|\bcrash|accident|drown|\brape|
    robbery|\brobbed|\bstab|\bremand|\barrested\b|\bnabbed\b|\bdrugs?\b|\bcharged with\b|\bscam(med|mers)?\b"""
ECONOMY_RE, POLITICS_RE, MALAYSIA_RE, SKIP_RE = (
    re.compile(re.sub(r"\n\s*", "", p), re.I) for p in (ECONOMY, POLITICS, MALAYSIA, SKIP)
)


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return ET.fromstring(resp.read())


def text_of(item, tag):
    return re.sub(r"\s+", " ", (item.findtext(tag) or "")).strip()


def keywords_of(item):
    # Malay Mail lists keywords in <dc:subject>; FMT uses <category>.
    subj = item.findtext("{http://purl.org/dc/elements/1.1/}subject") or ""
    cats = [c.text or "" for c in item.findall("category")]
    return " ".join([subj] + cats)


def main():
    cutoff = datetime.now(timezone.utc) - timedelta(days=MAX_AGE_DAYS)
    items, seen, failed = [], set(), []
    for source, url, feed_topic in FEEDS:
        try:
            root = fetch(url)
        except Exception as exc:  # keep going if one feed fails
            failed.append(source)
            print(f"FAIL  {url}: {exc}")
            continue
        count = 0
        for it in root.iter("item"):
            title, link = text_of(it, "title"), text_of(it, "link")
            if not title or not link or link in seen:
                continue
            try:
                when = parsedate_to_datetime(text_of(it, "pubDate")).astimezone(timezone.utc)
            except Exception:
                continue
            if when < cutoff or SKIP_RE.search(title):
                continue
            hay = title + " " + keywords_of(it)
            if feed_topic and not MALAYSIA_RE.search(hay):
                continue  # business story that isn't about Malaysia
            topics = []
            if feed_topic == "Economy" or ECONOMY_RE.search(hay):
                topics.append("Economy")
            if POLITICS_RE.search(hay):
                topics.append("Politics")
            if not topics:
                topics.append("Nation")
            seen.add(link)
            items.append({"title": title, "link": link, "source": source,
                          "time": when.isoformat(timespec="minutes"), "topics": topics})
            count += 1
        print(f"ok    {count:3d} {url}")
        time.sleep(0.5)

    if not items:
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
