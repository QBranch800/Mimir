import re
from urllib.parse import urlparse

OUTLETS = {
    "CNN": ["cnn.com"],
    "BBC": ["bbc.com", "bbc.co.uk"],
    "The Wall Street Journal": ["wsj.com"],
    "Reuters": ["reuters.com"],
    "Axios": ["axios.com"],
    "The New York Times": ["nytimes.com"],
    "Bloomberg": ["bloomberg.com"],
    "Al Jazeera": ["aljazeera.com"],
    "The Guardian": ["theguardian.com"],
    "The Washington Post": ["washingtonpost.com"],
    "Fox News": ["foxnews.com"],
    "Associated Press": ["apnews.com"],
    "CNBC": ["cnbc.com"],
    "The National": ["thenationalnews.com"],
    "Yahoo Finance": ["finance.yahoo.com"],
    "Financial Times": ["ft.com"],
    "The Economist": ["economist.com"],
    "Forbes": ["forbes.com"],
    "CBS News": ["cbsnews.com"],
    "Politico": ["politico.com", "politico.eu"],
    "NBC News": ["nbcnews.com"],
}
SITES = [site for sites in OUTLETS.values() for site in sites]

REPOST_SITES = {"finance.yahoo.com", "forbes.com"}
PRESS_RELEASE_SITES = ["markets.ft.com", "markets-origin.ft.com"]

OTHER_LANGUAGE_HOST = re.compile(
    r"^(?:ar|arabic|br|cn|cnnespanol|de|es|es-us|espanol|fr|hk|id|it|ja|jp|ko|kr|mx|pt|ru|tr|tw|zh)\.")
OTHER_LANGUAGE_PATH = re.compile(
    r"^/(?:pidgin|mundo|portuguese|afrique|arabic|persian|dari|pashto|urdu|hindi|bengali|gujarati|"
    r"marathi|nepali|punjabi|sinhala|tamil|telugu|burmese|indonesia|korean|japanese|thai|vietnamese|"
    r"zhongwen|chinese|azeri|kyrgyz|uzbek|russian|ukrainian|ukchina|serbian|turkce|turkish|hausa|igbo|"
    r"yoruba|swahili|somali|amharic|afaanoromoo|tigrinya|gahuza|cymrufyw|naidheachdan|espanol|"
    r"ar|de|es|fr|it|ja|ko|pt|pt-br|ru|zh|zh-hans|zh-hant)(?:/|$)")


def _within(host, site):
    return host == site or host.endswith("." + site)


def in_other_language(url):
    parts = urlparse(url or "")
    return bool(OTHER_LANGUAGE_HOST.match(parts.hostname or "")
                or OTHER_LANGUAGE_PATH.match(parts.path.lower()))


def site_of(url):
    host = urlparse(url or "").hostname or ""
    if any(_within(host, site) for site in PRESS_RELEASE_SITES):
        return None
    return next((site for site in SITES if _within(host, site)), None)
