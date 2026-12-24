import re
from urllib.parse import urlparse

SOURCES = {
    "monetary_policy": {"google"},
    "us_fiscal_policy": {"google"},
    "us_macro_data": {"google"},
    "geopolitics": {"google", "gdelt"},
    "tech_and_ai": {"google"},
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
}

_CORE_RE = {cat: re.compile("|".join(terms), re.I) for cat, terms in CORE.items()}

GUARDED = {"monetary_policy", "us_fiscal_policy", "us_macro_data"}

US_ONLY = {"us_fiscal_policy", "us_macro_data"}
_US_CASED = re.compile(r"\bU\.?S\.?A?\b|\bFed\b|\bFederal Reserve\b|\bPCE\b")
_US_WORDS = re.compile(
    r"united states|(?<!latin )(?<!south )(?<!central )(?<!north )(?<!anglo )\bamerica(?:n|ns)?\b|"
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


MAJOR_PRINT = re.compile(
    r"\bcpi\b|\bpce\b|consumer price|\bcore inflation\b|"
    r"\binflation (?:gauge|measure|metric|reading|report|data|rate|figures?|index|print)\b|"
    r"\binflation (?:hits?|holds?|stays?|remains?|r[io]ses?|falls?|fell|climb\w*|jump\w*|accelerat\w*|"
    r"cool\w*|eas(?:es|ed)|slow\w*|surg\w*|unexpectedly)\b|"
    r"\bpayrolls?\b|\bjobs report\b|\bunemployment rate\b", re.I)
PRINT_PREVIEW = re.compile(
    r"\bahead of\b|\bawait\w*|\bbrac(?:e|es|ing) for\b|\bpreview\b|\bwhat to (?:expect|watch)\b|"
    r"\b(?:is|are) expected to\b|\blooms?\b", re.I)
MIDDLE_PRINT = re.compile(
    r"\bgdp\b|gross domestic product|retail sales|\bism\b|\bpmi\b|purchasing managers|"
    r"\bppi\b|producer prices?|consumer spending", re.I)


def is_major_print(article):
    title = article.get("title") or ""
    return (bool(MAJOR_PRINT.search(title)) and not PRINT_PREVIEW.search(title)
            and on_topic(article, "us_macro_data"))


STATES_RESULT = re.compile(
    r"\d|\b(?:three|two|four|five|six)-(?:year|month)\b|\b(?:highs?|lows?|higher|lower|hotter|cooler|"
    r"unchanged|r[io]ses?|falls?|fell|climb\w*|jump\w*|drop\w*|accelerat\w*|cool\w*|slow\w*|eas(?:es|ed))\b",
    re.I)


def states_result(article):
    return bool(STATES_RESULT.search(article.get("title") or ""))


def macro_ceiling(article, age_hours):
    if is_major_print(article):
        fresh = age_hours is None or age_hours <= 24
        return 10 if fresh and article.get("summary") else 8
    return 7 if MIDDLE_PRINT.search(article.get("title") or "") else 6


CHIP_RULES = re.compile(
    r"(?=.*\b(?:chips?|chipmakers?|semiconductors?|nvidia)\b)"
    r"(?=.*\b(?:exports?|curbs?|bill|controls?|restrictions?|crackdown)\b)", re.I)
OTHER_TRADE_NEWS = re.compile(r"\btruce\b|\brare[- ]earths?\b", re.I)


def is_chip_rules(article):
    title = article.get("title") or ""
    return bool(CHIP_RULES.search(title)) and not OTHER_TRADE_NEWS.search(title)


SURPRISE = re.compile(r"\bsurpris\w*|\bunexpected\w*|\bemergency\b|\bshock\w*|\binterven\w*", re.I)


def monetary_ceiling(article):
    title = article.get("title") or ""
    if is_about_us({"title": title}):
        return 10
    return 7 if SURPRISE.search(title) else 5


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
