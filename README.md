<img src="assets/logo_rounded.png" alt="Mimir logo" width="80">

# Mimir

A daily briefing app that surfaces genuinely market-moving news across five fixed categories: monetary policy, US fiscal policy, US macroeconomic data, geopolitics, and tech and AI. Stories are picked for how much they could move a portfolio of US assets. It filters out the routine single-stock noise that fills most financial feeds.

## Status

Early development, but usable end to end. Every category draws on Google News searches, and geopolitics also draws on GDELT. It strictly filters what they return down to at most ten stories per category, scores those for significance with Gemini, and shows the leading story in each as a briefing you read in the browser. A local server adds a refresh button and somewhere to keep your API key, and the briefing refreshes itself when you open the app. [Running the pipeline yourself](#running-the-pipeline-yourself) describes each step.

## Setup

1. Clone this repo. You need Python 3.12, which is what the desktop builds use
2. Create a virtual environment: `python3 -m venv venv`
3. Activate it: `source venv/bin/activate` on macOS or Linux, `venv\Scripts\activate` on Windows
4. Install dependencies: `pip3 install -r requirements.txt`
5. Copy `.env.example` to `.env` and add your own Gemini API key, which is free, from
   aistudio.google.com. The news sources need no key.

## Reading the briefing

The briefing shows the single most significant story in each category, with a
reading pane beside it. Settings has a theme switch, a significance threshold, control over
which categories appear and in what order, and a way to clear saved stories.

Opening a story shows its image, the explanation written for it, and what it could mean for US
markets. A story
whose source gives no image shows a picture for its category instead, from
`assets/categories/`, both in the list and when it is opened. Saved stories keep their own copy on the device, so they stay in
Saved after they have dropped out of the day's briefing.

The best way to open it is to run the local server:

```
python3 app.py
```

then open `http://127.0.0.1:5111`. As well as the briefing, this gives you a Refresh button
that runs the pipeline from the page, and somewhere to paste your API key instead of editing
`.env` by hand. It listens on localhost only: it can run the pipeline and write your key, so
it is not something to expose to a network. Set `PORT` to use a different port. If 5111 is
already taken, for instance by the desktop app, it uses the next free one (5112 and so on)
and prints the address. It avoids port 5000 because macOS answers that with its AirPlay
receiver.

Run from the project folder like this, Mimir keeps its key, briefing and settings in that
folder. The desktop app keeps its own, separately (see below), so the two do not share a
briefing or saved stories.

You can also just open `index.html` from the file system. The pipeline writes the data as
`briefing_data.js` so that works with no server; refreshing and key entry are the only things
that need `app.py`. Without the server, you
[run the pipeline yourself](#running-the-pipeline-yourself).

### Keeping it up to date

When you open Mimir and the briefing is not from today, it builds a new one. There is no timer,
so nothing runs while Mimir is closed, and a refresh never happens behind your back. You can
also press Refresh now on the Today page at any time, or switch refreshing on open off in
Settings.

A refresh takes a few minutes, during which the previous briefing stays on screen. If you
would rather it was ready the moment you look, add Mimir to your Login Items (macOS) or Startup
folder (Windows), so it opens and refreshes when the computer starts.

If Gemini is out of requests for the day, Mimir says so and does not try again until the
allowance resets, since opening the app again before then would only fail the same way.

## As a desktop app

### Getting a build

Ready-made builds for macOS and Windows are on the
[releases page](https://github.com/QBranch800/Mimir/releases). Download the zip for your
system, unzip it and open the app. A release can go out with only one of the two when the
other could not be built at the time.

To build just for yourself on the machine you are sitting at, follow [Setup](#setup) and then
run `python3 build_desktop.py`.

### Opening it the first time

Neither build is signed with a paid developer certificate, so both systems will warn about it
once. This is about the app being unrecognised, not about anything being wrong with it.

- **macOS:** double-clicking shows "Apple could not verify Mimir is free of malware", offering
  only Move to Trash and Done. Click **Done**, then open **System Settings > Privacy &
  Security**, scroll to Security, and click **Open Anyway** next to the note about Mimir.
  Authenticate, then confirm **Open**. After that it launches normally.

  Control-clicking and choosing Open used to work and no longer does: Apple removed that
  bypass in macOS 15, so System Settings is the only route on current versions. The Open
  Anyway button appears for about an hour after a blocked attempt; if it is gone, double-click
  the app again to bring it back.
- **Windows:** SmartScreen shows "Windows protected your PC". Choose More info, then Run
  anyway.

### Where your data lives

Keys, fetched news and settings are kept in the folder your system uses for application data,
not inside the app, so updating or reinstalling never wipes them:

- macOS: `~/Library/Application Support/Mimir`
- Windows: `%APPDATA%\Mimir`

Set `MIMIR_DATA_DIR` to put them somewhere else. Every run also writes `run.log` there, which
is the first place to look if a refresh did not do what you expected.

On first run the app asks for your API key rather than showing an empty briefing.

### Publishing a release

This part is for the maintainer. Pushing a `v*` tag builds both apps and publishes them on the
releases page. If one build fails, or GitHub never finds a machine to run it on, the release
still goes out with whichever builds succeeded; it is skipped only if neither did. Running **Build desktop apps** from the Actions tab builds them without
publishing, leaving the zips attached to that run for two weeks. Either way they are built on
a real Mac and a real Windows machine, because PyInstaller cannot cross compile.

## Running the pipeline yourself

The app runs the pipeline for you whenever it refreshes. To run it from the command line
instead, activate the virtual environment and use one command:

```
python3 run_all.py
```

That runs the four steps below in order. If a news source cannot be reached the run carries
on with the others, but it stops if filtering or scoring fails, since there would
be no briefing to show.

Every story comes from one of 21 outlets, listed with their websites in `outlets.py`: CNN, the
BBC, The Wall Street Journal, Reuters, Axios, The New York Times, Bloomberg, Al Jazeera, The
Guardian, The Washington Post, Fox News, the Associated Press, CNBC, The National, Yahoo
Finance, the Financial Times, The Economist, Forbes, CBS News, Politico and NBC News. The
company press releases the Financial Times hosts on markets.ft.com are left out.

The individual steps can still be run on their own:

1. `fetch_google.py` fetches headlines for all five categories from Google News into
   `google_results.json`, by searching those outlets for the words that define each category
   ("Federal Reserve", "government shutdown", "jobless claims", "Iran", "OpenAI" and so on)
   over the last day. Google ignores the end of a query longer
   than about 200 characters, so each search names only as many outlets as fit, and each set
   of words is searched several times to cover them all. That makes this the slowest step, at
   around three minutes. When Google answers that it is busy, a search waits and is tried
   again, twice at most, rather than being skipped. It needs no API key. Google gives only a
   headline, an outlet and a link to a Google redirect page; step 4 fills in the rest.
2. `fetch_gdelt.py` adds geopolitics from GDELT's raw event files for the last 24 hours
   into `gdelt_results.json`. GDELT carries far fewer of those outlets than Google News does,
   and none of Reuters, AP or the paywalled papers, so it supplements the Google searches
   rather than standing alone. It keeps events between two countries, or involving a body such
   as the UN, reported by those outlets, leaves out live blogs, ranks the articles by how
   widely their events were reported, and reads the headline and summary of the top 20. An
   article whose page cannot be read is dropped rather than given a headline made from its
   address. It needs no key.
3. `filter_news.py` merges both into `filtered.json`, strictly, since every story it
   passes on costs part of a Gemini request. It drops anything more than 24 hours old, except US inflation and
   jobs figures, which are kept for three days so a big release still leads on quieter days after it,
   anything not from one of those outlets, any headline about a month two to five months
   back, noisy titles, stock tips, price-quote pages, recurring market roundups, live blogs,
   podcasts, videos and opinion pieces, and any story that is not plainly about a category its source
   was chosen for, judged by that category's own words. It merges near-duplicate titles,
   keeping a note of each other outlet's version of the story, then keeps at most ten stories
   per category, the ones carried by the most outlets, so a whole day
   normally fits in one Gemini request. A headline about something that moves markets, such as
   tariffs, export curbs, sanctions, oil supply, inflation or interest rates, counts as if four
   more outlets had carried it, and an exclusive of that kind as if eight had. Yahoo Finance and
   Forbes, which mostly repost or comment, only fill places the other outlets leave empty. A macro data release gets one of those ten however many
   outlets report it.
4. `score_news.py` asks Gemini to rate each article from 1 to 10 against the five categories,
   by how much the news could move US stocks, Treasuries and the dollar.
   First it finds the real address of each new Google News story and reads its summary and
   image from the outlet's own page, three at a time. When Google or an outlet answers that it
   is busy, Mimir waits and tries again, twice at most. Paywalled sites often refuse outright;
   those are not asked again, and their stories keep just their headline. Google News often gives
   an updated page today's date, so Mimir goes by the date in the article itself: one that turns
   out to be old is replaced with a current report of the same story, or dropped. So is a page
   that is only a video or audio clip. A summary always
   ends on a full sentence: when an outlet's description stops mid-sentence, Mimir completes
   it from the article's text, or shortens it to its last full sentence, or leaves it out. It
   tags each article with the category it belongs to, then checks its own work before writing
   `scored.json`:
   - a story filed under a category whose source it did not come from, or under monetary
     policy, fiscal policy or macro data without ever using that category's own vocabulary,
     is set aside as a misfile
   - US data releases are ranked by how much they usually move markets: inflation (CPI, PCE) and
     the monthly jobs report first, then GDP, retail sales, producer prices and business surveys
     (at most 7), then home sales, jobless claims and the rest (at most 6). An inflation or jobs
     report more than a day old gets at most 8, so a newer one can overtake it
   - the few stories the briefing will actually show are checked again in one small request,
     which can confirm them, move them to a better category, or set them aside, and which
     keeps the same event from leading two categories at once
   - in that same request, each of those stories is compared with later reports of it from
     everything that was fetched. If it has moved on, as when a bill that passed the House
     reaches the president, the briefing switches to the report of the latest step. Data
     releases are left alone, since a figure stands until the next one
   - other central banks get at most 5 (7 for a surprise), so the Fed leads monetary policy
     when it has made news

   If one of those stories has no summary because its outlet refused, Mimir tries up to three
   other outlets that ran the same report under a near-identical headline, as happens when an
   agency story appears on several sites, and shows the first one it can read instead: its
   headline, outlet, link, summary and image. A story told in different words elsewhere is
   never swapped in, since that would put another article under the same score.

   Finally it writes a short explanation of each of those stories, saying what happened and
   why it matters, from the article's own text where the outlet allows it to be read. It is
   told to use only facts the article states. Beside it goes a separate part on what the news
   could mean for US markets: stocks and sectors, Treasury yields, the dollar. That part is
   Gemini's reasoning rather than reporting, and it is told to invent no figures and give no
   advice. It is given the day's headlines on how US markets moved (`market_moves.json`, saved by
   step 3) and may state a move as fact only when one of those or the article reports it. Both are written once and kept.

   It uses `gemini-3.5-flash-lite`. If that is overloaded it falls back to
   `gemini-3.1-flash-lite`, which has its own free allowance. Those scores are marked
   provisional and scored again by the main model when it is free.

   Scoring is incremental: an article that already has a score in `scored.json` is left alone,
   so only new articles cost anything. If Gemini refuses a batch, those articles simply stay
   unscored and the next run picks them up, rather than the work being lost. Running it twice
   in a row is therefore cheap, and running it after a failed attempt is the way to finish the
   job. The free tier allows 20 requests a day and resets at midnight US Pacific time, which
   may not be midnight where you are.
