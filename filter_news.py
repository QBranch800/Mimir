import collections
import datetime
import difflib
import functools
import json
import math
import os
import re

import categories
import outlets
import paths

BLOCKED_TITLE_PATTERNS = [
    re.compile(r"\b[\d,]+ shares\b", re.I),
    re.compile(r"\b(takes?|buys?|acquires?|sells?)\b.*\b(position|stake|shares)\b", re.I),
    re.compile(r"\bstock holdings\b", re.I),
    re.compile(r"\b(average|consensus) (rating|recommendation)\b", re.I),
    re.compile(r"^(what|why|could|is|are|has|does|do)\b.{0,80}\([A-Z]{2,6}:[A-Z.]+\)", re.I),
    re.compile(r"\bstock (edges|gains?|holds?|slips?|trades?|heads?|dips?|climbs?)\b", re.I),
    re.compile(r"\bstocks? (is |are )?(surg|soar|jump|plung|tumbl|ralli|rall|sink|spik|"
               r"crater|slump|skyrocket)\w*", re.I),
    re.compile(r"\b(pre-?market|after-?hours) (trading|move|gains?|losses?|today)\b", re.I),
    re.compile(r"\bwhich .{0,40}\bis (a|the) better buy\b", re.I),
    re.compile(r"\b(stock|shares) an? (buy|sell)\b|\bshould you buy\b|\bstocks? to buy\b", re.I),
    re.compile(r"\bshares are (falling|rising|soaring|plunging|trading)\b", re.I),
    re.compile(r"\b(opened|moved|closed) (up|down) by [\d.]+%", re.I),
    re.compile(r"\bstock price, news, quote\b", re.I),
    re.compile(r"\bzacks\b", re.I),
    re.compile(r"\bmarket chatter\b", re.I),
    re.compile(r"\binvestigating (allegations|claims)\b|\bclass action\b|\bshareholder (alert|rights)\b", re.I),
    re.compile(r"^(file )?photos?\b|\bfile photo\b", re.I),
    re.compile(r"\bstock price\b.{0,20}\b(news|today)\b|\bstock news (&|and) headlines\b|"
               r"\bprices and news\b|\bseasonal returns\b|\bfinancials - |"
               r"\bprofile and biography\b", re.I),
    re.compile(r"\bno-brainer\b|\b(bull|bear) case\b|\bprice targets?\b|\btoo cheap to ignore\b|"
               r"\bbuy right now\b|\b(stocks?|shares?) (wins?|to (own|watch|avoid))\b|"
               r"\bmillionaire\b|\bscoops? up\b", re.I),
]

NOT_REPORTING_TITLE = re.compile(
    r"^(watch|podcast|opinion|commentary|advertisement|review|q&a|highlights?)\b\s*[:|-]?|"
    r"\bpodcasts?\b|\bnewsletter\b|\bopinion\s*[:|]|\|\s*opinion\b|\breview: |\bmarket talk\b|"
    r"\btech disruptors\b|\btraders react\b", re.I)

NOT_ENGLISH_TITLE = re.compile(
    r"\b(?:[Ww]etin|[Pp]ipo|[Pp]esin|[Kk]ontri|wey|dey)\b|[\u0370-\u1dff\u2e80-\ud7ff]{3}")

ROUNDUP_TITLE_PATTERNS = [
    re.compile(r"\bdaily open\b", re.I),
    re.compile(r"\bmarkets? brief\b", re.I),
    re.compile(r"\bwhat to expect in markets\b", re.I),
    re.compile(r"\bthis week in\b", re.I),
    re.compile(r"\bweek ahead\b", re.I),
    re.compile(r"\bweekly (recap|roundup|preview|wrap)\b", re.I),
    re.compile(r"\b(opening|closing) bell\b", re.I),
    re.compile(r"\bworld in brief\b|\bworld business report\b|^tracking trump\b", re.I),
]

LIVE_BLOG_TITLE = re.compile(
    r"^live\b|^(?:\w+ ){0,2}live\s*[:|]|\blive[- ](?:updates?|blog|coverage|analysis|commentary|results|"
    r"vote counts?|event|stream)\b|\bas it happened\b|[–—-]\s*live$", re.I)

SIMILARITY_THRESHOLD = 0.8

MAX_AGE_HOURS = 24
MAJOR_PRINT_MAX_AGE_HOURS = 72

MONTHS = ("January February March April May June July August September October November "
          "December").split()
SHORT_MONTHS = {"Feb": 2, "Apr": 4, "Jul": 7, "Aug": 8, "Sep": 9, "Sept": 9, "Oct": 10,
                "Nov": 11, "Dec": 12}
ALSO_WORDS = {"March", "May"}
AHEAD_WORDS = {"by", "until", "till", "through", "before", "next"}
MONTH_IN_TITLE = re.compile(
    r"(?:\b((?i:since|in|for|of|during|by|until|till|through|before|next))\s+"
    r"(?:(?i:last|early|late)\s+|(?i:mid)-)?)?"
    r"\b(" + "|".join([*MONTHS, *SHORT_MONTHS]) + r")\b(['’]s)?"
    r"(?:\.?,?\s+(?:\d{1,2},\s+)?(20\d\d)\b)?")
STALE_MONTHS_BACK = range(2, 6)

MAX_PER_CATEGORY = 10

US_MARKET_MOVE = re.compile(
    r"\bwall st(?:reet)?\b|\bu\.?s\.? (?:stocks?|stock indexes|stock futures|futures|dollar)\b|"
    r"\btreasur(?:y|ies)\b|\bs&p 500\b|\bnasdaq\b|\bdow\b|\bdollar\b|\bchip stocks\b", re.I)
YIELD_MOVE = re.compile(
    r"\btreasur(?:y|ies)\b.{0,30}\b(?:climb|r[io]se|fall|fell|jump|drop|slip|gain|eas|steady|higher|lower)", re.I)
MARKET_MOVES_KEPT = 14
DEVELOPMENT_CLOSENESS = 5.5
DEVELOPMENTS_KEPT = 14

MARKET_MOVING_BONUS = 4
MARKET_MOVING = re.compile(
    r"\btariffs?\b|\btrade (?:war|truce|deal|talks)\b|\bexport (?:curbs?|controls?|restrictions?|bans?)\b|"
    r"\bchip[- ](?:exports?|export|trade|bill)\b|\bchip smuggling\b|\brare earths?\b|\bsanctions?\b|"
    r"\boil (?:prices?|tankers?|supply|falls?|rises?|jumps?|surges?|settles?)\b|\bopec\b|"
    r"\bshipping\b|\bstrait of hormuz\b|\bred sea\b|\bantitrust\b|\bcredit rating\b|\bdowngrade\b|"
    r"\brate (?:cuts?|hikes?|decision|path)\b|\binflation\b|\bpayrolls\b|\bjobs report\b|"
    r"\bgovernment shutdown\b|\bdebt (?:ceiling|limit)\b|\btax (?:bill|cuts?|hike)\b|"
    r"\btreasury (?:yields?|auction)\b|\$\d[\d.,]* ?(?:billion|trillion)\b", re.I)

EXCLUSIVE = re.compile(r"^exclusive\b", re.I)
MARKET_RECAP = re.compile(
    r"\b(?:stocks?|shares|equities|stock indexes|futures|wall st(?:reet)?|dollar|euro|gold|currencies|"
    r"rupee|bitcoin)\b.{0,25}\b(?:rises?|falls?|gains?|slips?|advances?|swings?|ends?|climbs?|eases?|"
    r"steady|subdued|lackluster|weak|near|holds?|lift)\b", re.I)

FILLER_WORDS = set("a an and are as at be by for from has have in is it its new of on or over says than "
                   "that the to was were will with after amid".split())

OPPOSITES = [
    ({"raise", "raises", "raised", "hike", "hikes", "hiked", "boost", "increase", "increases"},
     {"cut", "cuts", "lower", "lowers", "lowered", "reduce", "reduces", "decrease", "decreases"}),
    ({"rise", "rises", "rose", "up", "gain", "gains", "higher", "climb", "climbs", "jump", "jumps"},
     {"fall", "falls", "fell", "down", "drop", "drops", "slip", "slips", "lower", "slide", "slides"}),
]

SOURCE_FILES = {
    "google_results.json": "google",
    "gdelt_results.json": "gdelt",
}

MACRO_RELEASES = [re.compile(p, re.I) for p in (
    r"jobless claims", r"payrolls|jobs report|unemployment rate", r"job openings|\bjolts\b",
    r"\bcpi\b|consumer price", r"\bpce\b", r"\bgdp\b|gross domestic product",
    r"\bism\b", r"\bpmi\b|purchasing managers", r"retail sales", r"new[- ]home sales",
    r"existing[- ]home sales|pending[- ]home sales", r"housing starts|building permits",
    r"durable goods", r"consumer (?:confidence|sentiment)", r"industrial production",
    r"trade deficit",
)]

unique = {}
total = 0
for name, feed in SOURCE_FILES.items():
    if not os.path.exists(paths.data(name)):
        continue
    with open(paths.data(name)) as f:
        for hint, articles in json.load(f).items():
            for article in articles:
                total += 1
                if article["url"] not in unique:
                    article["feed"] = feed
                    article["topic"] = hint
                    unique[article["url"]] = article

if not unique:
    raise SystemExit("No fetched news to filter. Run the fetch steps first.")


def normalize_title(title):
    title = title.lower()
    title = re.sub(r"\s+by (reuters|investing\.com|bloomberg)$", "", title)
    title = re.sub(r"[^a-z0-9 ]", "", title)
    return " ".join(title.split())


def age_hours(article, now):
    stamp = (article.get("time_published") or "").rstrip("Z")
    try:
        when = datetime.datetime.strptime(stamp[:15], "%Y%m%dT%H%M%S")
    except ValueError:
        return None
    return (now - when.replace(tzinfo=datetime.timezone.utc)).total_seconds() / 3600


def about_an_earlier_month(title, today):
    back = set()
    for lead, month, possessive, year in MONTH_IN_TITLE.findall(title):
        if lead.lower() == "since":
            continue
        number = SHORT_MONTHS.get(month) or MONTHS.index(month) + 1
        months = (today.month - number) % 12
        maybe_word = month in ALSO_WORDS and not (lead or possessive)
        ahead = (lead.lower() in AHEAD_WORDS
                 or (int(year or 0), number) > (today.year, today.month))
        if (maybe_word or ahead) and months > 1:
            continue
        back.add(months)
    return any(b in STALE_MONTHS_BACK for b in back) and not back & {0, 1}


def from_listed_outlet(article):
    return any(outlets.site_of(article.get(key)) for key in ("source_url", "url"))


def not_english(article):
    return (any(outlets.in_other_language(article.get(key)) for key in ("source_url", "url"))
            or bool(NOT_ENGLISH_TITLE.search(article["title"])))


def category_for(article):
    options = categories.categories_of(article["feed"])
    options.sort(key=lambda c: c != article["topic"])
    return next((c for c in options if categories.on_topic(article, c)), None)


def is_repost(article):
    return any(outlets.site_of(article.get(key)) in outlets.REPOST_SITES for key in ("source_url", "url"))


def contradict(a, b):
    a, b = set(a.split()), set(b.split())
    only_a, only_b = a - b, b - a
    return any((only_a & one and only_b & other) or (only_a & other and only_b & one)
               for one, other in OPPOSITES)


def nearly_same(a, b):
    if 2 * min(len(a), len(b)) < SIMILARITY_THRESHOLD * (len(a) + len(b)):
        return False
    shared = (letters(a) & letters(b)).total()
    if 2 * shared < SIMILARITY_THRESHOLD * (len(a) + len(b)):
        return False
    return (difflib.SequenceMatcher(None, a, b).ratio() >= SIMILARITY_THRESHOLD
            and not contradict(a, b))


@functools.lru_cache(maxsize=None)
def letters(text):
    return collections.Counter(text)


def version_of(article):
    return {"title": article["title"], "source": article["source"], "url": article["url"]}


def story_words(title):
    return {w.lower() for w in re.findall(r"\b[A-Z][A-Za-z0-9&-]{2,}", re.sub(r"['’]s\b", "", title))}


now = datetime.datetime.now(datetime.timezone.utc)
kept = []
kept_keys = []
dropped = {"too old": 0, "about an earlier month": 0, "not from a listed outlet": 0,
           "not in standard English": 0, "stock filler title": 0, "market roundup": 0, "live blog": 0,
           "not a news report": 0,
           "not plainly about its category": 0}
for article in unique.values():
    age = age_hours(article, now)
    if age is not None and age > MAX_AGE_HOURS:
        if (age > MAJOR_PRINT_MAX_AGE_HOURS or not categories.is_major_print(article)
                or MARKET_RECAP.search(article["title"])):
            dropped["too old"] += 1
            continue
        article["topic"] = "us_macro_data"
    if about_an_earlier_month(article["title"], now.astimezone()):
        dropped["about an earlier month"] += 1
        continue
    if not from_listed_outlet(article):
        dropped["not from a listed outlet"] += 1
        continue
    if not_english(article):
        dropped["not in standard English"] += 1
        continue
    if any(p.search(article["title"]) for p in BLOCKED_TITLE_PATTERNS):
        dropped["stock filler title"] += 1
        continue
    if any(p.search(article["title"]) for p in ROUNDUP_TITLE_PATTERNS):
        dropped["market roundup"] += 1
        continue
    if LIVE_BLOG_TITLE.search(article["title"]):
        dropped["live blog"] += 1
        continue
    if NOT_REPORTING_TITLE.search(article["title"]):
        dropped["not a news report"] += 1
        continue
    category = category_for(article)
    if not category:
        dropped["not plainly about its category"] += 1
        continue
    article["topic"] = category

    key = normalize_title(article["title"])
    match = None
    for i, other_key in enumerate(kept_keys):
        if nearly_same(key, other_key):
            match = kept[i]
            break

    if match:
        match["coverage_count"] += 1
        match["also_covered_by"].append(article["source"])
        match["alternates"].append(version_of(article))
        continue

    article["coverage_count"] = 1
    article["also_covered_by"] = []
    article["alternates"] = []
    kept.append(article)
    kept_keys.append(key)

print(f"{total} fetched -> {len(unique)} after URL dedupe -> {len(kept)} after filters and title dedupe")
for reason, count in dropped.items():
    if count:
        print(f"  {count:4} dropped: {reason}")

name_counts = collections.Counter(w for a in unique.values() for w in story_words(a["title"]))
rare_limit = max(3, len(unique) * 0.02)


def rare_names(article):
    return {w for w in story_words(article["title"]) if name_counts[w] <= rare_limit}


def outlet(source):
    words = re.sub(r"^the\s+|[!.]com\b|!", "", source.lower()).split()
    return words[0] if words else source


def title_words(article):
    return set(normalize_title(article["title"]).split()) - FILLER_WORDS


def release(article):
    return next((i for i, p in enumerate(MACRO_RELEASES) if p.search(article["title"])), None)


def pick(pool):
    names = [rare_names(a) for a in pool]
    words = [title_words(a) for a in pool]
    releases = [release(a) if a["topic"] == "us_macro_data" else None for a in pool]

    def same_story(i, j):
        shared = len(words[i] & words[j])
        return (len(names[i] & names[j]) >= 2
                or (releases[i] is not None and releases[i] == releases[j])
                or (shared >= 4 and shared >= 0.5 * min(len(words[i]), len(words[j]))))

    weights = []
    for i, article in enumerate(pool):
        carried = {article["source"], *article["also_covered_by"]}
        carried |= {pool[j]["source"] for j in range(len(pool)) if j != i and same_story(i, j)}
        recap = MARKET_RECAP.search(article["title"])
        bonus = MARKET_MOVING_BONUS if MARKET_MOVING.search(article["title"]) and not recap else 0
        if bonus and EXCLUSIVE.search(article["title"]):
            bonus *= 2
        weights.append(len({outlet(s) for s in carried}) + bonus)

    order = sorted(range(len(pool)), key=lambda i: pool[i].get("time_published") or "", reverse=True)
    order.sort(key=lambda i: (is_repost(pool[i]), -weights[i], -(pool[i].get("gdelt_weight") or 0)))

    chosen = []
    for i in order:
        same = next((c for c in chosen if same_story(i, c)), None)
        if same is not None:
            kept_one = pool[same]
            kept_one["coverage_count"] += pool[i]["coverage_count"]
            kept_one["also_covered_by"] = sorted({*kept_one["also_covered_by"], pool[i]["source"]})
            continue
        if len(chosen) < MAX_PER_CATEGORY:
            chosen.append(i)
    return [pool[i] for i in chosen]


def story_stems(article):
    return {w[:-1] if len(w) > 3 and w.endswith("s") else w for w in title_words(article)}


stems = {a["url"]: story_stems(a) for a in kept}
stem_counts = collections.Counter(w for found in stems.values() for w in found)


def developments_of(article):
    mine = stems[article["url"]]
    related = []
    for other in kept:
        if other is article or MARKET_RECAP.search(other["title"]):
            continue
        shared = mine & stems[other["url"]]
        closeness = sum(math.log(len(kept) / stem_counts[w]) for w in shared)
        if len(shared) >= 2 and closeness >= DEVELOPMENT_CLOSENESS:
            related.append((is_repost(other), -closeness, other))
    related.sort(key=lambda r: r[:2])
    return [{**{key: other[key] for key in ("title", "source", "url", "time_published")},
             "closeness": round(-distance, 1)}
            for _, distance, other in related[:DEVELOPMENTS_KEPT]]


picked = []
for category in categories.SOURCES:
    pool = [a for a in kept if a["topic"] == category]
    chosen = pick(pool)
    picked += chosen
    print(f"  {category:17} {len(pool):4} candidates -> {len(chosen)} sent for scoring")
for article in picked:
    article["developments"] = developments_of(article)
print(f"{len(picked)} articles go to Gemini")

market_moves = sorted((a for a in unique.values()
                       if (YIELD_MOVE.search(a["title"]) or US_MARKET_MOVE.search(a["title"])
                           and MARKET_RECAP.search(a["title"]))
                       and from_listed_outlet(a) and not is_repost(a) and not not_english(a)
                       and (age_hours(a, now) or 0) <= MAX_AGE_HOURS + 12),
                      key=lambda a: a["time_published"], reverse=True)[:MARKET_MOVES_KEPT]
with open(paths.data("market_moves.json"), "w") as f:
    json.dump([{key: a[key] for key in ("title", "source", "time_published")} for a in market_moves],
              f, indent=2)

with open(paths.data("filtered.json"), "w") as f:
    json.dump(picked, f, indent=2)
