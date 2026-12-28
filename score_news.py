import datetime
import hashlib
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor

import httpx
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel

import categories
import outlets
import pages
import paths

load_dotenv(paths.data(".env"), override=True)

_key = os.getenv("GEMINI_API_KEY")
if not _key:
    raise SystemExit(
        "No Gemini key. Add GEMINI_API_KEY in Settings, or to "
        + paths.data(".env") + " (free key at aistudio.google.com)."
    )
_env_file = paths.data(".env")
_from_file = os.path.exists(_env_file) and any(
    line.strip().startswith("GEMINI_API_KEY=") for line in open(_env_file))
print(f"Using Gemini key from "
      f"{_env_file if _from_file else 'the environment, not from a file'} "
      f"(ends ...{_key[-4:]})")
GEMINI_TIMEOUT = 60
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"),
                      http_options=types.HttpOptions(timeout=GEMINI_TIMEOUT * 1000))

MODELS = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]
BATCH_SIZE = 50
MAX_ATTEMPTS = 3
RETRY_CODES = {429}
REQUEST_BUDGET = 10
SECOND_CHANCE_WAIT = 30
VERIFY_WAIT = 20
MIN_SCORE = 4
SUMMARY_CHARS = 300
GOOGLE_LOOKUPS_AT_ONCE = 3
ALTERNATES_TO_TRY = 3
MAX_AGE_HOURS = 24
MAJOR_PRINT_MAX_AGE_HOURS = 72

SYSTEM_PROMPT = """You rate news articles for a daily briefing that covers exactly five categories.
Score an article's significance only in relation to these:

1. Monetary policy: central bank actions, statements, rate decisions, speeches, or meeting
   minutes from the Fed, ECB, BoE, BoJ, or other major central banks.
2. US fiscal policy: US government budget, taxation, spending, or debt/deficit policy actions.
3. US macroeconomic data: CPI, PCE, jobs reports, GDP, PMI, retail sales, and other major US
   economic releases. A report of the figures belongs here, even when it calls them the Fed's
   preferred measure; what the Fed will do about them is monetary policy.
4. Geopolitics: events with material economic or market relevance, such as conflicts,
   sanctions, elections, trade policy, or major diplomatic developments.
5. Tech and AI: major moves by the companies that shape AI and computing: the big AI labs
   (OpenAI, Anthropic, Google DeepMind, Meta, xAI and their peers), the hyperscalers and
   cloud giants (Microsoft, Amazon, Google, Oracle), and the chipmakers (Nvidia, TSMC, AMD,
   Intel, Broadcom, ASML). That means new frontier models, very large compute, chip or data
   centre deals, chip capacity and supply, serious AI safety or security incidents, and a
   change of leadership or a governance crisis at one of those companies (a chief executive
   resigning, being ousted or reinstated, a boardroom fight, a scandal that puts the
   leadership in question); plus technology regulation, export controls and antitrust. US
   limits on chip exports belong here, not in geopolitics, even when China is the target.
   Stock picks, dividends, share price moves, analyst ratings, routine earnings, and minor
   product or app updates do not belong here.

An article that does not fall into any of these five categories is noise for this briefing,
whatever else it is about, and should score 1-2 even if it involves a well-known company or a
large dollar figure.

Judge an article by its subject, not by what it mentions in passing. Policy, data or conflict
named as background does not make a company story one of the five categories. Ask what the
article is actually reporting: if the answer is one company's share price, valuation, earnings,
analyst ratings, contracts or prospects, the category is "none" and the score is 1-2, however
weighty the backdrop it cites. For example:
- "These two agribusinesses soar if the US-China summit yields concessions" is a stock call
  using a summit as its premise. It is "none", not geopolitics.
- "Company X could be 26% undervalued after supply deal jitters" is a valuation piece. It is
  "none", not geopolitics, even if the jitters come from a government's trade decision.
- "A new US mine nears startup with EXIM Bank financing" is one project being built. It is
  "none", not US fiscal policy, which means budget, taxation or spending decisions themselves.
- "L3Harris awarded $876 million Navy contract" is one company winning a contract. It is
  "none", not US fiscal policy, however large the sum.
- "Medicare lab fee changes hit BillionToOne and CareDx" is about two companies' revenue. It is
  "none". A rule change reported as its effect on named companies is a company story.
- "Why is X stock surging premarket?" is a share price move. It is always "none".
The same story told the other way round does belong: "US and China agree agricultural
concessions at summit" is geopolitics, because the agreement is the subject.

Tech and AI is the exception to the one-company rule, because there a single company's move
is often the news itself. A major move by one of the AI labs, hyperscalers, cloud giants or
chipmakers named above belongs in tech_and_ai: "Anthropic signs $11.6 billion computing deal
with Akamai", "OpenAI releases a new frontier model", "Rogue AI model breaks into a government
website", "Nvidia's chief executive resigns amid scandal". If a headline leads with the share
price or with someone's reaction but the cause is such a move, as in "Akamai shares jump 26%
after $11.6 billion Anthropic deal" or "President welcomes Nvidia CEO's reinstatement", judge
the move. Their share prices, valuations, dividends, analyst ratings and stock picks are still
"none", as are smaller companies' products and contracts.

Keep to the level each category names:
- US fiscal policy means the US federal government: Congress, the Treasury, the White House
  budget, federal taxes and federal spending decisions. A state legislature, a city council, a
  utility's rates or a regulator's fee schedule is not it, even when money is involved.
- Monetary policy means central banks: the Fed, ECB, BoE, BoJ and their peers setting rates,
  guidance, balance sheets or the money itself. Commercial banks building products, even
  digital money products, are not monetary policy.
- If an article sits on the edge of a category, it does not belong there. It is better for a
  category to have nothing today than to fill it with something that only nearly fits.

Significance means how much the news itself could move a portfolio of US assets: US stocks,
Treasuries and the dollar. Two things follow from that:
- Put the event ahead of the market's reaction to it. "House votes to tighten chip export
  restrictions" or "Core inflation hits a three-year high" is the news; "Stocks advance despite
  chip uncertainty" or "Gold slips after inflation data" only reports prices, and scores no
  higher than 4.
- A story with no clear route to US markets scores no higher than 5, however widely it is
  covered. A foreign cabinet change, a protest or a cultural boycott usually has none; a
  threat to oil supply, shipping, chips or trade with the US has a direct one.
- Economic releases are not equal. Inflation (CPI, PCE) and the monthly jobs report move
  markets most and score 8-10. GDP, retail sales, producer prices, ISM and PMI score 5-7.
  Home sales, housing starts, weekly jobless claims, durable goods, sentiment surveys and
  revisions score 3-6. Within each range, a surprise scores higher than a figure that is
  unchanged or as expected.
- The Fed comes first among central banks. News about the ECB, the Bank of Japan, the Bank of
  England or the Bank of Canada scores no higher than 5 unless it is a surprise big enough to
  move US yields or the dollar.
- US policy that decides what the largest US companies may sell, to whom, or on what terms
  scores 8-10 while it is being decided: chip export controls, tariffs, a major antitrust
  ruling. A foreign company's own investment or lobbying plans score no higher than 6.

Score each article's significance from 1 to 10:
- 9-10: a major event in one of the five categories that could move whole markets or the
  economy (a rate decision, a surprise CPI print, a war or major sanctions package, a
  government shutdown or debt-ceiling resolution)
- 6-8: a real development in one of the five categories, but narrower or incremental (a
  central bank official's speech, a single data revision, a regional escalation, a trade
  policy proposal)
- 3-5: only loosely touches one of the five categories, or is a minor and expected data point
- 1-2: does not meaningfully relate to any of the five categories (single-company news,
  analyst commentary, product launches, routine corporate filings, industry press releases)

Each article line shows: id | source | how many outlets covered the story | title | summary.
- Some articles have no summary, only a title. Score those conservatively and do not assume
  details the title does not state.
- Wider coverage (more outlets) is a mild signal that a story matters, but never a reason on
  its own to score high.
- Give each article a story_id. Articles about the same underlying event or story must share
  the same story_id, and unrelated articles must have different story_ids.
  A data release and what the Fed is expected to do because of it are two different stories.
- Give each article the category it belongs to, as one of exactly these strings:
  "monetary_policy", "us_fiscal_policy", "us_macro_data", "geopolitics", "tech_and_ai", or
  "none" if it does not belong to any of the five. Judge this by what the article is reporting,
  not by the publication or section it came from, and not by context it merely mentions.
- The category and the score have to agree. A category other than "none" means the article is
  genuinely about that subject, so it should score at least 3. "none" always scores 1-2.

Give a one-sentence reason for each score. Return one entry per article, using the id given."""


PROMPT_VERSION = hashlib.sha256(SYSTEM_PROMPT.encode()).hexdigest()[:12]


CATEGORY_KEYS = ["monetary_policy", "us_fiscal_policy", "us_macro_data", "geopolitics",
                 "tech_and_ai"]

VERIFY_PROMPT = """You check the finalists of a daily market briefing before anyone reads
them. Each line gives an article and the category it was filed under. Say which category
the article genuinely belongs to: usually the one it was filed under, sometimes another,
often none.

- monetary_policy: central banks setting interest rates, guidance, balance sheets or money
  itself (the Fed, ECB, Bank of England, Bank of Japan and their peers), including what their
  leaders say about policy in speeches, testimony and minutes. Commercial banks, even
  building money-like products, are not monetary policy.
- us_fiscal_policy: the US federal government's budget, taxes, spending and debt (Congress,
  the Treasury, the White House budget). Not states, cities, utilities or fee schedules.
- us_macro_data: US economic releases and what they show: CPI, jobs, GDP, PMI, retail sales.
- geopolitics: conflicts, sanctions, elections, trade policy and diplomacy with economic or
  market weight.
- tech_and_ai: major moves by the big AI labs (OpenAI, Anthropic, Google DeepMind, Meta, xAI),
  the hyperscalers and cloud giants (Microsoft, Amazon, Google, Oracle) and the chipmakers
  (Nvidia, TSMC, AMD, Intel, Broadcom, ASML): new frontier models, very large compute, chip
  or data centre deals, chip supply, serious AI safety or security incidents, a chief
  executive resigning, being ousted or reinstated, or another leadership or governance
  crisis; plus tech regulation, export controls and antitrust. US limits on chip exports belong
  here, not in geopolitics, even when China is the target.

The answer is "none" when the article is really about one company (its shares, valuation,
earnings, analyst ratings, contracts, products or prospects), even if it names a policy, a
war or a data release as background. The exception is tech_and_ai: a major move by one of
the companies named there is the news itself, even when the headline leads with a share
price or with someone's reaction. Their share prices, dividends and stock picks are still
none. It is also "none" when
the article only nearly fits.
When unsure, say none: the briefing would rather show nothing in a category than something
wrong.

A finalist may be followed by later reports, numbered and in time order. The briefing must show
where a story stands now, so check whether it has moved on since the finalist was written: a bill
passed by one chamber has since passed the other, reached the president, been signed or vetoed; a
threat has been carried out or withdrawn; talks have ended in a deal; a first toll or figure has
been replaced. If so, set newer to the number of the later report that best states the latest
step of that same story, and set what_changed to what is true now that was not when the
finalist was written, in a few words. If you cannot name such a change, there is none. Never
choose a headline that bundles several stories, or one that repeats the finalist in other
words. Prefer a report of what happened or what a decision-maker said over
commentary, company angles and share prices. Set newer to -1 when the finalist is still the
latest step, when later reports only repeat it or react to it, or when they are about something
else, and leave what_changed empty. An economic release stays current until the next one.

If two articles report the same event, set same_event_as on the later one to the id of the
earlier one. Otherwise set it to -1.

Give a one-sentence reason. Return one entry per article, using the id given."""

VERIFY_VERSION = hashlib.sha256(VERIFY_PROMPT.encode()).hexdigest()[:12]
FINALISTS_PER_CATEGORY = 3

EXPLAIN_PROMPT = """You write the short explanation shown under each story in a daily market
briefing. Each article comes with its category, outlet and headline, a short summary, and,
when the outlet allows it, part of the article's own text. Some also list other outlets'
reports of the same story: use the facts in those too, and prefer the figures and the forecast
they beat or missed over a general statement. Where reports disagree on a detail, leave it out.
Related headlines come with their times; ignore any that are about something else. Use them to
say where the story stands now: lead with the latest step, and give earlier steps only as
background. Never present an earlier step as the news when a later one is listed. Some come with
a background report from another outlet, to be used for its facts. Say what stage something has
reached, such as who has passed a bill and whose decision is next, only when a source says so;
if the sources do not say, leave the stage out rather than guess.

For each one, write two parts.

explainer: three to five plain sentences, about 60 to 100 words, saying what happened and why
it matters for the economy. Use only facts stated in what you are given: never add numbers,
names, dates or causes it does not contain. If you are given little more than a headline,
write one or two sentences that explain it without adding anything. Do not open by repeating
the headline.

market_impact: two to four plain sentences, about 40 to 70 words, on how this news has affected
or could affect US financial markets. Here you may reason beyond the article, using how markets
usually respond to this kind of news.
- Name what is exposed and in which direction: US stocks and the sectors most affected,
  Treasury yields and bond prices, the dollar, or oil and gold where they matter. Leave out
  the ones this news does not touch.
- Give the reason for each move in a few words, so a reader without a finance background can
  follow it. Bond prices fall when yields rise.
- Say how markets have reacted only if the article or one of the market headlines at the top
  reports it, and only what it reports. Futures dipping is not the stock market falling, and
  if stocks later closed the other way, say how they closed. Do not credit a move to this news
  unless the source does.
- Everything else is a possibility: write "could", "may" or "tends to". Never write that
  something fell, rose or will happen when no source says so.
- Say what would change the picture when that is clear, such as a decision still to come.
- If the news is unlikely to move US markets much, say that plainly in one sentence.
- Never invent figures, price levels or probabilities, and never tell the reader to buy, sell
  or hold anything.

Return one entry per article, using the id given."""

EXPLAIN_VERSION = hashlib.sha256(EXPLAIN_PROMPT.encode()).hexdigest()[:12]
ARTICLE_CHARS = 1500
RELATED_REPORTS = 8
BACKGROUND_TO_TRY = 5
BACKGROUND_MIN_CHARS = 400


class Verdict(BaseModel):
    id: int
    category: str
    same_event_as: int
    newer: int
    what_changed: str
    reason: str


class Explanation(BaseModel):
    id: int
    explainer: str
    market_impact: str


class Score(BaseModel):
    id: int
    score: int
    reason: str
    story_id: int
    category: str


requests_made = 0
out_of_quota = False
exhausted = set()
overloaded = set()
last_model = None


def is_daily_quota(error):
    text = str(error)
    return "429" in text and ("PerDay" in text or "per day" in text)


def score_batch(batch, chars, models=None):
    lines = []
    for i, article in enumerate(batch):
        lines.append(
            f"id {i} | {article['source']} | {article['coverage_count']} outlet(s) | "
            f"{article['title']} | {article['summary'][:chars]}"
        )
    return ask("\n".join(lines), len(batch), SYSTEM_PROMPT, list[Score], models)


def ask(contents, size, system, schema, models=None):
    global out_of_quota, last_model

    for model in (models or MODELS):
        if model in exhausted or model in overloaded:
            continue
        result = _try_model(model, contents, system, schema)
        if result == "next":
            continue
        if result is not None:
            last_model = model
        return result

    if len(exhausted) == len(MODELS):
        out_of_quota = True
        print("Every model is out of requests for today. The free tier resets at "
              "midnight US Pacific.")
    else:
        print(f"Every model refused this request. Leaving these {size} articles "
              f"for a later run.")
    return None


def _try_model(model, contents, system, schema):
    global requests_made

    for attempt in range(MAX_ATTEMPTS):
        if requests_made >= REQUEST_BUDGET:
            print(f"Stopping: this run has already used its budget of {REQUEST_BUDGET} "
                  f"requests.")
            return None

        try:
            requests_made += 1
            response = client.models.generate_content(
                model=model,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    response_mime_type="application/json",
                    response_schema=schema,
                    temperature=0,
                ),
            )
            return json.loads(response.text)
        except Exception as e:
            if is_daily_quota(e):
                exhausted.add(model)
                print(f"{model} is out of requests for today, trying the next model.")
                return "next"
            if isinstance(e, httpx.TimeoutException):
                overloaded.add(model)
                print(f"{model} did not answer within {GEMINI_TIMEOUT}s, using the next model "
                      f"for the rest of this run.")
                return "next"
            code = getattr(e, "code", None)
            if code in (503, 504, 404):
                overloaded.add(model)
                reason = {503: "is overloaded (503)", 504: "took too long (504)"}.get(
                    code, "is not available (404)")
                print(f"{model} {reason}, using the next model for the rest of this run.")
                return "next"
            if code not in RETRY_CODES or attempt == MAX_ATTEMPTS - 1:
                print(f"Batch failed on {model}: {e}")
                return None
            wait = 10 * 2 ** attempt
            print(f"Error {e.code}, retrying in {wait}s (attempt {attempt + 2} of {MAX_ATTEMPTS}; "
                  f"{requests_made} of {REQUEST_BUDGET} budgeted requests used)...")
            time.sleep(wait)


with open(paths.data("filtered.json")) as f:
    articles = json.load(f)

previous = {}
if os.path.exists(paths.data("scored.json")):
    try:
        with open(paths.data("scored.json")) as f:
            loaded = [a for a in json.load(f) if "significance" in a]
        previous = {a["url"]: a for a in loaded if a.get("prompt_version") == PROMPT_VERSION}
        stale = len(loaded) - len(previous)
        if stale:
            print(f"{stale} articles were scored under an earlier version of the prompt, "
                  f"so they will be scored again.")
    except (ValueError, KeyError, TypeError):
        print("scored.json could not be read, so everything will be scored afresh.")


def add_alternates(article, versions):
    alternates = article.setdefault("alternates", [])
    known = {article["url"], article.get("article_url")} | {v["url"] for v in alternates}
    for version in versions:
        if version["url"] not in known:
            known.add(version["url"])
            alternates.append(version)


current = {a["url"]: a for a in articles}
scored = [a for url, a in previous.items() if url in current]
for article in scored:
    article["feed"] = current[article["url"]]["feed"]
    article["topic"] = current[article["url"]]["topic"]
    article["developments"] = current[article["url"]].get("developments", [])
    if current[article["url"]]["summary"] and not article.get("earlier_title"):
        article["summary"] = current[article["url"]]["summary"]
    add_alternates(article, current[article["url"]].get("alternates", []))
todo = [a for a in articles if a["url"] not in previous]

if scored:
    print(f"{len(scored)} articles already have a score and are kept as they are.")
    dropped = len(previous) - len(scored)
    if dropped:
        print(f"{dropped} scored articles are no longer in filtered.json and are discarded.")
if not todo:
    print("Nothing new to score.")

todo.sort(key=lambda a: a.get("topic") or "")


def age_hours(article):
    try:
        when = datetime.datetime.strptime((article.get("time_published") or "")[:15], "%Y%m%dT%H%M%S")
    except ValueError:
        return None
    now = datetime.datetime.now(datetime.timezone.utc)
    return (now - when.replace(tzinfo=datetime.timezone.utc)).total_seconds() / 3600


def correct_date(article, page):
    day = pages.first_published(article["article_url"], (page or {}).get("date"))
    stamp = (article.get("time_published") or "")[:8]
    if not day or not stamp:
        return
    if (datetime.datetime.strptime(stamp, "%Y%m%d").date() - day).days >= 2:
        article["time_published"] = day.strftime("%Y%m%dT235959")


def is_stale(article):
    age = age_hours(article)
    limit = MAJOR_PRINT_MAX_AGE_HOURS if categories.is_major_print(article) else MAX_AGE_HOURS
    return age is not None and age > limit


def report_from(version):
    link = version["url"]
    if pages.is_google_news(link):
        link = pages.resolve_google_news(link)
    if not link or pages.is_clip(link) or outlets.in_other_language(link):
        return None
    page = pages.read_page(link)
    if pages.not_english(link, page):
        return None
    report = {**version, "article_url": link, "summary": (page or {}).get("summary", ""),
              "banner_image": (page or {}).get("banner_image", "")}
    correct_date(report, page)
    return None if is_stale(report) else report


def move_to(article, report):
    article["also_covered_by"] = sorted({*article["also_covered_by"], article["source"]} - {report["source"]})
    article["earlier_title"] = article["title"]
    for key in ("title", "source", "article_url", "time_published", "summary", "banner_image"):
        article[key] = report[key]
    article["alternates"] = []
    article["coverage_count"] = max(article["coverage_count"], len(
        {d["source"] for d in article.get("developments", [])}))
    article.pop("explain_version", None)


def find_replacement(article):
    tried = 0
    for version in article.get("developments", []):
        if tried == ALTERNATES_TO_TRY:
            break
        if not categories.on_topic(version, article["topic"]):
            continue
        tried += 1
        report = report_from(version)
        if report:
            move_to(article, report)
            return
    article["stale"] = True


def read_google_story(article):
    real = pages.resolve_google_news(article["url"])
    if not real:
        return
    article["article_url"] = real
    page = pages.read_page(real)
    if page:
        article["summary"] = page["summary"]
        article["banner_image"] = page["banner_image"]
    correct_date(article, page)
    if is_stale(article):
        article["google_misdated"] = True
        find_replacement(article)
    elif pages.is_clip(real) or pages.not_english(real, page):
        find_replacement(article)


google = [a for a in todo if pages.is_google_news(a["url"])]
if google:
    print(f"Reading the pages behind {len(google)} Google News stories...")
    with ThreadPoolExecutor(GOOGLE_LOOKUPS_AT_ONCE) as pool:
        list(pool.map(read_google_story, google))
    print(f"  found {sum(1 for a in google if a.get('article_url'))} of them; "
          f"{sum(1 for a in google if a['summary'])} had a summary and "
          f"{sum(1 for a in google if a['banner_image'])} an image")
    renewed = sum(1 for a in google if a.get("earlier_title"))
    stale = sum(1 for a in google if a.get("stale"))
    if renewed or stale:
        print(f"  {renewed + stale} were old, not in English or only a video or audio clip: "
              f"{renewed} replaced with a current report, {stale} dropped")
    todo = [a for a in todo if not a.get("stale")]


misdated = {a["url"] for a in scored + google if a.get("google_misdated")}
for article in scored + todo:
    article["developments"] = [d for d in article.get("developments", []) if d["url"] not in misdated]


def score_and_record(batch):
    scores = score_batch(batch, SUMMARY_CHARS)
    if scores is None:
        return False

    stories = {}
    for item in scores:
        if 0 <= item["id"] < len(batch):
            apart = item["category"] if item["category"] in ("monetary_policy", "us_macro_data") else ""
            stories.setdefault((item["story_id"], apart), []).append((item, batch[item["id"]]))

    for members in stories.values():
        best_item, best = max(members, key=lambda m: (
            categories.fits(m[1], m[0]["category"]), bool(m[1]["summary"]),
            m[0]["category"] == "us_macro_data" and categories.is_major_print(m[1])
            and categories.states_result(m[1]), m[0]["score"]))
        best["significance"] = max(item["score"] for item, _ in members
                                   if item["category"] == best_item["category"])
        best["significance_reason"] = best_item["reason"]
        best["category"] = best_item["category"]
        best["scored_by"] = last_model
        best["prompt_version"] = PROMPT_VERSION
        for _, other in members:
            if other is not best:
                best["coverage_count"] += other["coverage_count"]
                best["also_covered_by"] += [other["source"]] + other["also_covered_by"]
        best["also_covered_by"] = sorted(set(best["also_covered_by"]))
        best["related"] = [{"source": o["source"], "title": o["title"], "summary": o["summary"]}
                           for _, o in members if o is not best][:RELATED_REPORTS]
        scored.append(best)
        for _, other in members:
            if other is not best:
                other.update({"significance": 0, "category": "none", "merged_into": best["url"],
                              "significance_reason": "Same story as another article.",
                              "scored_by": last_model, "prompt_version": PROMPT_VERSION})
                scored.append(other)

    return True


for start in range(0, len(todo), BATCH_SIZE):
    batch = todo[start:start + BATCH_SIZE]
    print(f"Scoring articles {start + 1}-{start + len(batch)} of {len(todo)} still to do...")
    if not score_and_record(batch):
        if out_of_quota or requests_made >= REQUEST_BUDGET:
            print("Stopping here. Run this again later to score the rest.")
            break
        continue
    if start + BATCH_SIZE < len(todo):
        time.sleep(13)

done = {a["url"] for a in scored}
leftover = [a for a in todo if a["url"] not in done]
if leftover and not out_of_quota and requests_made < REQUEST_BUDGET:
    print(f"{len(leftover)} articles were refused. Trying them once more in {SECOND_CHANCE_WAIT}s...")
    time.sleep(SECOND_CHANCE_WAIT)
    overloaded.clear()
    for start in range(0, len(leftover), BATCH_SIZE):
        if not score_and_record(leftover[start:start + BATCH_SIZE]):
            print("Still refused. They will be tried the next time Mimir opens.")
            break

if not scored:
    raise SystemExit("Nothing was scored, so scored.json was left untouched.")

PRIMARY = MODELS[0]
provisional = [a for a in scored if a.get("scored_by") and a["scored_by"] != PRIMARY
               and not a.get("merged_into")]
if provisional and PRIMARY not in overloaded and PRIMARY not in exhausted:
    print(f"{len(provisional)} articles have provisional scores from a fallback model. "
          f"Trying {PRIMARY} for them...")
    upgraded = 0
    for start in range(0, len(provisional), BATCH_SIZE):
        batch = provisional[start:start + BATCH_SIZE]
        scores = score_batch(batch, SUMMARY_CHARS, models=[PRIMARY])
        if not scores:
            print("The primary model is busy again, so the rest keep their provisional "
                  "scores until a later run.")
            break
        for item in scores:
            if 0 <= item["id"] < len(batch):
                article = batch[item["id"]]
                article["significance"] = item["score"]
                article["significance_reason"] = item["reason"]
                article["category"] = item["category"]
                article["scored_by"] = PRIMARY
                article["prompt_version"] = PROMPT_VERSION
                upgraded += 1
    print(f"Upgraded {upgraded} of {len(provisional)} provisional scores.")
elif provisional:
    print(f"{len(provisional)} articles have provisional scores from a fallback model. "
          f"They will be re-scored when {PRIMARY} is free.")


def rank(article):
    return (article["significance"], article.get("coverage_count") or 1,
            article.get("time_published") or "")


def set_aside(article, reason):
    article["category_claimed"] = article.get("category")
    article["category"] = "none"
    article["significance"] = min(article["significance"], 2)
    article["significance_reason"] = reason


guarded = 0
for article in scored:
    category = article.get("category") or "none"
    if category != "none" and not article.get("merged_into") and not categories.fits(article, category):
        if article.get("feed") not in categories.SOURCES.get(category, ()):
            set_aside(article, f"Filed under {category}, which takes its stories from another source.")
        else:
            set_aside(article, f"Filed under {category} without ever mentioning it.")
        guarded += 1
if guarded:
    print(f"The category check set aside {guarded} articles that cannot stand in the category they were filed under.")


def apply_ceilings():
    for article in scored:
        if article.get("category") == "geopolitics" and categories.is_chip_rules(article):
            if article.get("verified_category") == "geopolitics":
                article["verified_category"] = "tech_and_ai"
            article["category"] = "tech_and_ai"
        if article.get("category") == "us_macro_data":
            ceiling = categories.macro_ceiling(article, age_hours(article))
            article["significance"] = min(article["significance"], ceiling)
        elif article.get("category") == "monetary_policy":
            article["significance"] = min(article["significance"], categories.monetary_ceiling(article))


apply_ceilings()


def leaders():
    picked = []
    for category in CATEGORY_KEYS:
        picked += sorted((a for a in scored if a.get("category") == category
                          and a["significance"] >= MIN_SCORE and not a.get("merged_into")),
                         key=rank, reverse=True)[:FINALISTS_PER_CATEGORY]
    return picked


def later_reports(article):
    since = article.get("time_published") or ""
    return sorted((d for d in article.get("developments", []) if d["time_published"] > since),
                  key=lambda d: d["time_published"])


def newest_report(article):
    return max((d["time_published"] for d in later_reports(article)), default="")


def finalists():
    return [a for a in leaders() if not (a.get("verify_version") == VERIFY_VERSION
                                         and a.get("verified_category") == a["category"]
                                         and newest_report(a) <= a.get("checked_until", ""))]


def when(stamp):
    try:
        return datetime.datetime.strptime(stamp[:13], "%Y%m%dT%H%M").strftime("%d %b %H:%M")
    except ValueError:
        return "time unknown"


def current_time():
    return datetime.datetime.now(datetime.timezone.utc).strftime("It is now %d %b %Y %H:%M UTC.")


if overloaded and finalists():
    time.sleep(VERIFY_WAIT)
    overloaded.clear()

for _ in range(2):
    batch = finalists()
    if not batch or out_of_quota or requests_made >= REQUEST_BUDGET:
        break
    print(f"Checking {len(batch)} finalists...")
    later = [later_reports(a) for a in batch]
    lines = [current_time()]
    lines += [f"id {i} | filed under {a['category']} | {when(a['time_published'])} | {a['source']} | "
              f"{a['title']} | {a['summary'][:400]}"
              + "".join(f"\n    later report {n} | {when(d['time_published'])} | {d['source']} | {d['title']}"
                        for n, d in enumerate(later[i]))
              for i, a in enumerate(batch)]
    verdicts = ask("\n".join(lines), len(batch), VERIFY_PROMPT, list[Verdict])
    if not verdicts:
        print("Could not check the finalists this time; they are shown unchecked.")
        break

    by_id = {v["id"]: v for v in verdicts if 0 <= v["id"] < len(batch)}
    moved = removed = 0
    for i, article in enumerate(batch):
        verdict = by_id.get(i)
        if not verdict:
            continue
        filed, actual = article["category"], verdict["category"]
        article["verify_reason"] = verdict["reason"]
        if actual == filed:
            pass
        elif actual in CATEGORY_KEYS and categories.fits(article, actual):
            article["category_claimed"] = filed
            article["category"] = actual
            moved += 1
        else:
            set_aside(article, verdict["reason"])
            removed += 1
        article["verify_version"] = VERIFY_VERSION
        article["verified_category"] = article["category"]

    for i, article in enumerate(batch):
        j = by_id.get(i, {}).get("same_event_as", -1)
        if not 0 <= j < len(batch) or j == i:
            continue
        other = batch[j]
        if "none" not in (article["category"], other["category"]) and article["category"] != other["category"]:
            weaker, stronger = sorted((article, other), key=rank)
            set_aside(weaker, "Same event as the lead story in another category.")
            weaker["duplicate_of"] = stronger["url"]
            removed += 1

    print(f"Checked {len(batch)}: {len(batch) - moved - removed} confirmed, {moved} moved to "
          f"a better category, {removed} set aside.")

    overtaken = []
    for i, article in enumerate(batch):
        article["checked_until"] = newest_report(article)
        newer = by_id.get(i, {}).get("newer", -1)
        if not by_id.get(i, {}).get("what_changed", "").strip():
            newer = -1
        if (0 <= newer < len(later[i]) and article["category"] not in ("none", "us_macro_data")
                and categories.on_topic(later[i][newer], article["category"])):
            overtaken.append((article, later[i][newer]))
    with ThreadPoolExecutor(GOOGLE_LOOKUPS_AT_ONCE) as pool:
        reports = list(pool.map(lambda pair: report_from(pair[1]), overtaken))
    for (article, _), report in zip(overtaken, reports):
        if not report or (outlets.site_of(report["article_url"]) in outlets.REPOST_SITES
                          and outlets.site_of(article.get("article_url")) not in outlets.REPOST_SITES):
            continue
        twin = next((a for a in scored if a is not article and a["category"] != "none"
                     and a.get("article_url") == report["article_url"]), None)
        if twin:
            set_aside(article, "Overtaken by a later report that is already in the briefing.")
            article["duplicate_of"] = twin["url"]
            continue
        print(f"  moved on: {article['title'][:70]} -> {report['title'][:70]}")
        print(f"    because {by_id[batch.index(article)]['what_changed'][:140]}")
        move_to(article, report)


apply_ceilings()


def readable_version(article):
    tried = {article["source"]}
    for version in article.get("alternates", []):
        if len(tried) > ALTERNATES_TO_TRY:
            break
        if version["source"] in tried:
            continue
        tried.add(version["source"])
        link = version["url"]
        if pages.is_google_news(link):
            link = pages.resolve_google_news(link)
        page = pages.read_page(link) if link else None
        if page and page["summary"] and not pages.not_english(link, page):
            dated = {**version, "article_url": link, "time_published": article["time_published"]}
            correct_date(dated, page)
            if is_stale(dated):
                continue
            return version, link, page
    return None


def lend_summary(article):
    found = readable_version(article)
    if not found:
        return False
    version, link, page = found
    covered = {*article["also_covered_by"], article["source"]}
    article["also_covered_by"] = sorted(covered - {version["source"]})
    article.update({"title": version["title"], "source": version["source"], "article_url": link,
                    "summary": page["summary"],
                    "banner_image": page["banner_image"] or article.get("banner_image", "")})
    article.pop("explain_version", None)
    return True


headline_only = [a for a in leaders() if not a.get("summary") and a.get("alternates")]
if headline_only:
    print(f"Looking for a readable version of {len(headline_only)} leading stories that have "
          f"no summary...")
    with ThreadPoolExecutor(GOOGLE_LOOKUPS_AT_ONCE) as pool:
        lent = sum(pool.map(lend_summary, headline_only))
    print(f"  found one for {lent} of them")


def article_text(article):
    link = article.get("article_url") or article["url"]
    return "" if pages.is_google_news(link) else pages.read_text(link)


def background_for(article):
    nearest = sorted((d for d in article.get("developments", [])
                      if categories.on_topic(d, article["category"])),
                     key=lambda d: -d.get("closeness", 0))
    for version in nearest[:BACKGROUND_TO_TRY]:
        report = report_from(version)
        text = pages.read_text(report["article_url"]) if report else ""
        if len(text) >= BACKGROUND_MIN_CHARS:
            return f"\nbackground, {when(report['time_published'])}, {report['source']}: " \
                   f"{report['title']}. {text[:ARTICLE_CHARS]}"
    return ""


def market_headlines():
    try:
        with open(paths.data("market_moves.json")) as f:
            moves = json.load(f)
    except (OSError, ValueError):
        return ""
    return "How US markets have moved, newest first:\n" + "\n".join(
        f"- {when(m['time_published'])}, {m['source']}: {m['title']}" for m in moves) + "\n\n"


def unexplained():
    return [a for a in leaders() if a.get("explain_version") != EXPLAIN_VERSION]


for _ in range(3):
    to_explain = unexplained()
    if not to_explain or out_of_quota or requests_made >= REQUEST_BUDGET:
        break
    if all(model in overloaded or model in exhausted for model in MODELS):
        print(f"Gemini is busy. Waiting {SECOND_CHANCE_WAIT}s before writing the explanations...")
        time.sleep(SECOND_CHANCE_WAIT)
        overloaded.clear()
    print(f"Writing explanations for {len(to_explain)} stories...")
    with ThreadPoolExecutor(8) as pool:
        texts = list(pool.map(article_text, to_explain))
    with ThreadPoolExecutor(GOOGLE_LOOKUPS_AT_ONCE) as pool:
        backgrounds = list(pool.map(lambda pair: "" if pair[1] else background_for(pair[0]),
                                    zip(to_explain, texts)))
    lines = [f"id {i} | {a['category']} | {when(a['time_published'])} | {a['source']} | {a['title']}\n"
             f"summary: {a['summary'][:400]}"
             + (f"\narticle text: {text[:ARTICLE_CHARS]}" if text else "")
             + "".join(f"\nalso reported by {r['source']}: {r['title']}. {r['summary'][:300]}"
                       for r in a.get("related", []))
             + "".join(f"\nrelated headline, {when(d['time_published'])}, {d['source']}: {d['title']}"
                       for d in a.get("developments", []))
             + backgrounds[i]
             for i, (a, text) in enumerate(zip(to_explain, texts))]
    explanations = ask(current_time() + "\n\n" + market_headlines() + "\n\n".join(lines), len(to_explain), EXPLAIN_PROMPT, list[Explanation])
    if not explanations:
        print("Could not write the explanations this time.")
        continue
    written = 0
    for item in explanations:
        if (0 <= item["id"] < len(to_explain) and item["explainer"].strip()
                and item["market_impact"].strip()):
            to_explain[item["id"]]["explainer"] = item["explainer"].strip()
            to_explain[item["id"]]["market_impact"] = item["market_impact"].strip()
            to_explain[item["id"]]["explain_version"] = EXPLAIN_VERSION
            written += 1
    print(f"Wrote {written} explanations.")


for article in scored:
    article["summary"] = pages.whole_sentences(article.get("summary"))

scored.sort(key=rank, reverse=True)
briefing = [a for a in scored if a["significance"] >= MIN_SCORE]

with open(paths.data("scored.json"), "w") as f:
    json.dump(scored, f, indent=2)

with open(paths.data("briefing_data.js"), "w") as f:
    f.write("window.MIMIR_DATA = ")
    json.dump(scored, f)
    f.write(";\n")

print(f"Scored {len(scored)} of {len(articles)} articles; "
      f"{len(briefing)} scored {MIN_SCORE} or above. Top 15:")
for article in briefing[:15]:
    print(f"{article['significance']:>2}  x{article['coverage_count']}  [{article['topic']}] {article['title']}")
