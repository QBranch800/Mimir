import datetime
import email.utils
import html
import json
import time
import xml.etree.ElementTree as ET
from urllib.parse import quote

import requests

import outlets
import pages
import paths

SEARCH_URL = "https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en"
QUERIES = {
    "monetary_policy": [
        '"Federal Reserve" OR "FOMC" OR "the Fed" OR "rate cut" OR "rate hike"',
        '"European Central Bank" OR "ECB" OR "Bank of England" OR "Bank of Japan"',
        '"central bank" OR "monetary policy" OR "interest rates" OR "rate decision"',
    ],
    "us_fiscal_policy": [
        '"government shutdown" OR "funding bill" OR "continuing resolution" OR "stopgap"',
        '"debt ceiling" OR "federal deficit" OR "national debt" OR "Congressional Budget Office"',
        '"appropriations" OR "spending bill" OR "federal budget" OR "budget reconciliation"',
        '"tax bill" OR "tax cuts" OR "tax credit" Congress',
    ],
    "us_macro_data": [
        '"jobless claims" OR "jobs report" OR "nonfarm payrolls" OR "unemployment rate"',
        '"consumer price index" OR "CPI" OR "PCE" inflation US',
        '"GDP" US economy',
        '"retail sales" OR "consumer sentiment" OR "consumer confidence" US',
        '"PMI" OR "ISM" OR "durable goods" OR "housing starts" OR "home sales" US',
    ],
    "geopolitics": [
        '"Iran" OR "Israel" OR "Gaza" OR "Lebanon" OR "Hezbollah" OR "Houthis"',
        '"Russia" OR "Ukraine" OR "NATO" OR "Kremlin"',
        '"China" OR "Taiwan" OR "North Korea" OR "Beijing"',
        '"sanctions" OR "ceasefire" OR "airstrikes" OR "missile" OR "blockade"',
        '"prime minister" OR "foreign minister" OR "summit" OR "trade talks"',
    ],
    "tech_and_ai": [
        '"OpenAI" OR "Anthropic" OR "xAI" OR "DeepMind" OR "Meta AI"',
        '"Nvidia" OR "TSMC" OR "AMD" OR "Broadcom" OR "ASML" OR "AI chips"',
        '"Microsoft" OR "Amazon Web Services" OR "Google Cloud" OR "Oracle" AI',
        '"data center" OR "export controls" OR "AI regulation" OR "antitrust" tech',
    ],
    "commodities": [
        '"crude oil" OR "Brent" OR "WTI" OR "oil prices" OR "OPEC"',
        '"gold price" OR "silver price" OR "precious metals" OR "copper"',
        '"natural gas" OR "LNG" OR "energy prices"',
        '"wheat" OR "corn" OR "soybeans" OR "coffee" OR "cocoa"',
        '"lithium" OR "iron ore" OR "commodity prices"',
    ],
    "earnings": [
        '"quarterly earnings" OR "quarterly results" OR "earnings report" OR "earnings season"',
        '"revenue guidance" OR "profit guidance" OR "earnings beat" OR "earnings miss"',
        '"merger" OR "acquisition" OR "takeover" OR "buyout"',
        '"IPO" OR "initial public offering" OR "stock split" OR "buyback"',
    ],
    "bonds_and_currencies": [
        '"Treasury yield" OR "bond yield" OR "10-year yield" OR "yield curve"',
        '"bond auction" OR "bond market" OR "credit spread" OR "fixed income"',
        '"dollar index" OR "DXY" OR "forex" OR "exchange rate"',
        '"euro" OR "yen" OR "sterling" OR "yuan" currency',
    ],
}
LOOKBACK = "1d"
MAX_QUERY_CHARS = 190


def search_text(query, sites):
    return f"when:{LOOKBACK} ({query}) ({' OR '.join('site:' + site for site in sites)})"


def site_groups(query):
    groups = [[]]
    for site in outlets.SITES:
        if groups[-1] and len(search_text(query, groups[-1] + [site])) > MAX_QUERY_CHARS:
            groups.append([])
        groups[-1].append(site)
    return groups


def search(text):
    url = SEARCH_URL.format(query=quote(text))
    response = pages.fetch("GET", url)
    response.raise_for_status()
    return ET.fromstring(response.content).findall(".//item")


def article(item):
    source = (item.findtext("source") or "").strip()
    source_tag = item.find("source")
    title = html.unescape(item.findtext("title") or "").strip()
    if source and title.endswith(" - " + source):
        title = title[: -len(" - " + source)]
    try:
        when = email.utils.parsedate_to_datetime(item.findtext("pubDate"))
        published = when.astimezone(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S")
    except (TypeError, ValueError):
        published = ""
    return {
        "title": title,
        "url": (item.findtext("link") or "").strip(),
        "source": source,
        "source_url": source_tag.get("url", "") if source_tag is not None else "",
        "time_published": published,
        "summary": "",
        "banner_image": "",
    }


results = {}
worked = 0
for category, queries in QUERIES.items():
    seen = set()
    for query in queries:
        for sites in site_groups(query):
            try:
                items = search(search_text(query, sites))
            except (requests.RequestException, ET.ParseError) as exc:
                print(f"Skipping a {category} search: {type(exc).__name__}")
                continue
            worked += 1
            for item in items:
                found = article(item)
                if found["title"] and found["url"] and found["url"] not in seen:
                    seen.add(found["url"])
                    results.setdefault(category, []).append(found)
            time.sleep(1)
    print(f"{category:17} {len(results.get(category, [])):4} articles")

if not worked:
    raise SystemExit("Google News could not be reached, so google_results.json was left untouched.")

with open(paths.data("google_results.json"), "w") as f:
    json.dump(results, f, indent=2)
print(f"Saved {sum(len(v) for v in results.values())} articles to google_results.json")
