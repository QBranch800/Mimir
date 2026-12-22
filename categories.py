import re
from urllib.parse import urlparse

SOURCES = {
    "monetary_policy": {"google"},
    "us_fiscal_policy": {"google"},
    "us_macro_data": {"google"},
    "geopolitics": {"google", "gdelt"},
    "tech_and_ai": {"google"},
    "commodities": {"google"},
    "earnings": {"google"},
    "bonds_and_currencies": {"google"},
}

CORE = {
    "monetary_policy": [
        r"central banks?", r"federal reserve", r"\bthe fed\b", r"\bfed(?:'s)?\b", r"\bfomc\b",
        r"interest rates?", r"rate (?:cut|hike|rise|decision|path|outlook)s?",
        r"monetary policy", r"\becb\b", r"european central bank", r"bank of england",
        r"\bboe\b", r"bank of japan", r"\bboj\b", r"swiss national bank", r"\bsnb\b",
        r"people'?s bank of china", r"\bpboc\b", r"reserve bank", r"bank of canada",
        r"\bpowell\b", r"\blagarde\b", r"quantitative (?:easing|tightening)",
        r"policy rate", r"benchmark rate", r"basis points?", r"inflation target",
    ],
    "us_fiscal_policy": [
        r"federal budget", r"budget (?:deal|bill|resolution|deficit|request|proposal|office|talks|fight)",
        r"\bdeficits?\b", r"debt (?:ceiling|limit)", r"national debt", r"government shutdown",
        r"\bshutdown\b", r"appropriations?", r"spending (?:bill|package|cuts?|plan|deal|levels?)",
        r"stopgap", r"continuing resolution", r"budget reconciliation",
        r"tax (?:bill|cut|cuts|plan|code|credits?|hike|increase|package|reform|revenue|rates?)",
        r"\btreasury (?:secretary|department)\b", r"\bbessent\b", r"\bcbo\b",
        r"congressional budget office", r"\birs\b", r"federal spending", r"government funding",
        r"funding (?:bill|deadline|lapse|package)", r"white house budget", r"\bomb\b",
        r"tariff revenue", r"\bstimulus\b",
        r"fiscal (?:policy|package|plan|stimulus|deficit|cliff|hawks?|outlook|position|rules?|responsibility)",
    ],
    "us_macro_data": [
        r"\bcpi\b", r"consumer prices?", r"\binflation\b", r"jobs report", r"payrolls?",
        r"unemployment", r"jobless claims", r"\bgdp\b", r"gross domestic product",
        r"\bpmi\b", r"purchasing managers", r"retail sales", r"consumer spending",
        r"consumer (?:confidence|sentiment)", r"\bpce\b", r"housing starts", r"home sales",
        r"durable goods", r"industrial production", r"\bism\b", r"business activity",
        r"economic (?:data|growth|activity|report)", r"\brecession\b", r"labor market",
        r"job (?:openings|growth|gains|losses)", r"wage growth", r"productivity",
    ],
    "geopolitics": [
        r"\bwar\b", r"conflict", r"fighting", r"military", r"troops", r"missiles?",
        r"drones?", r"\bstrikes?\b", r"invasion", r"sanctions?", r"tariffs?",
        r"trade (?:war|deal|talks|tensions|dispute|pact|agreement)", r"summit",
        r"ceasefire", r"peace (?:talks|deal|plan)", r"elections?", r"\bvote\b",
        r"diplomat", r"\bnato\b", r"united nations", r"\bun\b", r"nuclear", r"embargo",
        r"\bcoup\b", r"border", r"strait", r"blockade", r"\btalks\b", r"treaty",
        r"president", r"prime minister", r"foreign minister", r"government",
        r"\bchin(?:a|ese)\b", r"\brussia(?:ns?)?\b", r"\bukrain(?:e|ians?)\b",
        r"\biran(?:ians?)?\b", r"\bisrael(?:is?)?\b", r"\bgaza\b", r"\btaiwan(?:ese)?\b",
        r"north korea", r"middle east", r"opec", r"oil", r"\blebanon\b", r"hezbollah",
        r"\bhouthis?\b", r"\bkremlin\b", r"\bbeijing\b", r"air ?strikes?",
    ],
    "tech_and_ai": [
        r"\bai\b", r"artificial intelligence", r"\bchips?\b", r"chipmakers?",
        r"semiconductors?", r"data cent(?:er|re)s?", r"\bllms?\b", r"language models?",
        r"export controls?", r"antitrust", r"big tech", r"hyperscalers?",
        r"cyber ?attacks?", r"\bhack", r"quantum comput", r"\bcompute\b",
        r"\bfoundr(?:y|ies)\b", r"\bcloud\b",
        r"\bopenai\b", r"\banthropic\b", r"\bdeepmind\b", r"\bxai\b", r"\bchatgpt\b",
        r"\bmistral\b", r"\bdeepseek\b",
        r"\bnvidia\b", r"\btsmc\b", r"\bamd\b", r"\bintel\b", r"\bbroadcom\b", r"\basml\b",
        r"\bmicron\b", r"\bmicrosoft\b", r"\balphabet\b", r"\bgoogle\b",
        r"amazon web services", r"\baws\b", r"\boracle\b", r"\bcoreweave\b",
    ],
    "commodities": [
        r"\bcrude oil\b", r"\bbrent\b", r"\bwti\b", r"oil prices?",
        r"\bnatural gas\b", r"\blng\b",
        r"\bgold\b", r"\bsilver\b", r"\bcopper\b", r"\biron ore\b", r"\blithium\b",
        r"precious metals?",
        r"\bwheat\b", r"\bcorn\b", r"\bsoy(?:beans?)?\b", r"\bcoffee\b", r"\bcocoa\b",
        r"\bcommodit(?:y|ies)\b", r"\bopec\b",
        r"oil (?:output|supply|demand|production|market|inventor(?:y|ies))",
        r"energy (?:prices?|market|crisis|supply)",
    ],
    "earnings": [
        r"\bearnings\b", r"quarterly (?:results?|report|profit|revenue)",
        r"\brevenue\b", r"\bprofit\b", r"\bnet income\b",
        r"\bguidance\b", r"\beps\b", r"earnings per share",
        r"\bmergers?\b", r"\bacquisitions?\b", r"\bm&a\b", r"\btakeover\b",
        r"\bbuyout\b", r"\bipo\b", r"initial public offering",
        r"\bspin-?off\b", r"(?:stock|share) (?:split|buyback|repurchase)",
    ],
    "bonds_and_currencies": [
        r"treasury yields?", r"bond yields?", r"yield curve",
        r"\b(?:10|2|5|20|30)-year\b", r"\byields?\b",
        r"bond (?:auction|market|rally|rout|selloff|sell-off)",
        r"credit spreads?", r"fixed income", r"sovereign (?:debt|bonds?)",
        r"dollar (?:index|strength|weakness)",
        r"\bdxy\b", r"\bforex\b", r"foreign exchange",
        r"\beuro\b", r"\byen\b", r"\byuan\b", r"\bsterling\b", r"\brenminbi\b",
        r"exchange rates?", r"\bcurrency\b",
        r"junk bonds?", r"high[- ]yield",
        r"corporate bonds?", r"municipal bonds?",
    ],
}

_CORE_RE = {cat: re.compile("|".join(terms), re.I) for cat, terms in CORE.items()}

GUARDED = {"monetary_policy", "us_fiscal_policy", "us_macro_data", "commodities",
           "earnings", "bonds_and_currencies"}

US_ONLY = {"us_fiscal_policy", "us_macro_data"}
_US_CASED = re.compile(r"\bU\.?S\.?A?\b")
_US_WORDS = re.compile(
    r"united states|(?<!latin )(?<!south )(?<!central )(?<!north )\bamerica(?:n|ns)?\b|"
    r"white house|\bthe fed\b|\bwashington\b|\btrump\b|\birs\b|\bcbo\b|\bbessent\b|"
    r"wall street|\bdow\b|s&p 500|\bnasdaq\b|\bbls\b|bureau of labor|commerce department|"
    r"\brepublicans?\b|\bdemocrats?\b|\bgop\b",
    re.I)
_US_SHARED_WORDS = re.compile(
    r"\bcongress|\bsenate\b|\btreasury\b|\bfederal\b|"
    r"\bhouse (?:passes|passed|votes?|voted|republicans|democrats|speaker|majority)\b",
    re.I)
_FOREIGN = re.compile(
    r"\b(?:canad(?:a|ian|ians)|ottawa|ontario|quebec|alberta|british columbia|manitoba|"
    r"saskatchewan|nova scotia|carney|britain|british|england|scotland|scottish|wales|welsh|"
    r"westminster|whitehall|downing street|hmrc|obr|starmer|australian?|canberra|chalmers|"
    r"albanese|new zealand|india|modi|sitharaman|lok sabha|rajya sabha|crores?|lakhs?|rupees?|"
    r"pakistan|pakistani|bangladesh|sri lanka|nepal|nigerian?|kenyan?|ghana|south africa|"
    r"philippines?|filipinos?|marcos|malaca[ñn]ang|manila|malaysian?|ringgit|indonesia|"
    r"singapore|germany|german|bundestag|ireland|irish|eurozone|euro area|european union|"
    r"(?<!new )mexico|mexican|brazil|brazilian|argentina|chile|colombia|peru|uk)\b|\bu\.k\.",
    re.I)
_FOREIGN_SITE = re.compile(
    r"\.(?:ca|ph|uk|au|nz|in|pk|bd|lk|np|ng|ke|gh|za|my|sg|id|de|ie|mx|br|ar|cl|pe)$")


def is_about_us(article):
    text = _text(article)
    if _US_CASED.search(text) or _US_WORDS.search(text):
        return True
    return bool(_US_SHARED_WORDS.search(text)) and not is_foreign(article)


def is_foreign(article):
    sites = [urlparse(article.get(key) or "").netloc for key in ("source_url", "article_url")]
    return bool(_FOREIGN.search(f"{_text(article)} {article.get('source') or ''}")
                or any(_FOREIGN_SITE.search(site) for site in sites if site))


def _text(article):
    return f"{article.get('title') or ''} {article.get('summary') or ''}"


def categories_of(feed):
    return [category for category, feeds in SOURCES.items() if feed in feeds]


def on_topic(article, category):
    if category in US_ONLY and not is_about_us(article):
        return False
    return bool(_CORE_RE[category].search(_text(article)))


def fits(article, category):
    if article.get("feed") not in SOURCES.get(category, ()):
        return False
    if category not in GUARDED:
        return True
    return on_topic(article, category)
