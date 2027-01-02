"""
Morning Brief v1
Pulls the day's market numbers, asks Claude to write the 5-part brief
(numbers / what moved and why / what's coming / Canada corner / takeaway),
saves it to briefs/YYYY-MM-DD.md and optionally emails it.

Run:
    python brief.py            # real data (needs keys in environment)
    python brief.py --demo     # sample numbers, no data keys needed
    python brief.py --no-email # skip the email step
"""

import argparse
import datetime as dt
import html
import os
import random
import re
import smtplib
import ssl
import sys
from email.message import EmailMessage
from pathlib import Path
from urllib.parse import urlsplit

import requests

# ---------------------------------------------------------------------------
# 1. WHAT GOES IN THE NUMBERS SECTION (edit these lists to change the brief)
# ---------------------------------------------------------------------------
# kind: "index"/"price"/"fx" -> show % change; "rate" -> show change in bps

# FRED (free, one key): https://fred.stlouisfed.org/docs/api/api_key.html
FRED_SERIES = {
    "S&P 500": ("SP500", "index"),
    "Nasdaq": ("NASDAQCOM", "index"),
    "US 10Y yield": ("DGS10", "rate"),
    "WTI oil ($/bbl)": ("DCOILWTICO", "price"),
    "Natural gas ($/MMBtu)": ("DHHNGSP", "price"),
    "VIX": ("VIXCLS", "index"),
    "US dollar index": ("DTWEXBGS", "index"),
}

# Bank of Canada Valet API (free, no key)
BOC_SERIES = {
    "Canada 10Y yield": ("BD.CDN.10YR.DQ.YLD", "rate"),
    "USD/CAD": ("FXUSDCAD", "fx"),
}

# Financial Modeling Prep (free tier key, optional): https://site.financialmodelingprep.com
# Each entry lists symbols to try in order. If the first is not on your plan,
# the next one is used and the row is labelled with it.
FMP_SYMBOLS = {
    "TSX": ([("^GSPTSE", "TSX"), ("XIU.TO", "TSX (via XIU ETF)"), ("EWC", "Canada (via EWC ETF)")], "index"),
    "Gold ($/oz)": ([("GCUSD", "Gold ($/oz)")], "price"),
    "Bitcoin": ([("BTCUSD", "Bitcoin")], "price"),
}

# Display order in the brief
ORDER = [
    "S&P 500", "Nasdaq", "TSX",
    "US 10Y yield", "Canada 10Y yield",
    "WTI oil ($/bbl)", "Gold ($/oz)", "Natural gas ($/MMBtu)",
    "USD/CAD", "US dollar index",
    "VIX", "Bitcoin",
]

# Sample data for --demo (made up, for testing only)
SAMPLE = {
    "S&P 500": (6812.4, 6771.8, "index"),
    "Nasdaq": (23050.1, 22844.6, "index"),
    "TSX": (28140.0, 28028.3, "index"),
    "US 10Y yield": (4.18, 4.13, "rate"),
    "Canada 10Y yield": (3.21, 3.18, "rate"),
    "WTI oil ($/bbl)": (61.20, 63.03, "price"),
    "Gold ($/oz)": (3980.5, 3961.2, "price"),
    "Natural gas ($/MMBtu)": (3.42, 3.38, "price"),
    "USD/CAD": (1.392, 1.395, "fx"),
    "US dollar index": (121.4, 121.6, "index"),
    "VIX": (16.8, 17.9, "index"),
    "Bitcoin": (98500.0, 97200.0, "price"),
}

# Claude settings
MODEL = os.getenv("BRIEF_MODEL", "claude-sonnet-5-5")          # research + writing (uses web search)
FAST_MODEL = os.getenv("BRIEF_FAST_MODEL", "claude-haiku-5-5")  # formatting and level rewrites (cheaper)
WEB_SEARCH_TOOL = os.getenv("BRIEF_SEARCH_TOOL", "web_search_20250305")

TIMEOUT = 20


# ---------------------------------------------------------------------------
# 2. FETCHING THE NUMBERS
# ---------------------------------------------------------------------------
def safe_err(e, n=400):
    """Error text for the log, with API keys in web addresses hidden."""
    return re.sub(r"(api_?key=)[^&\s'\")]+", r"\1***", str(e), flags=re.I)[:n]


def fred_latest_two(series_id, key):
    r = requests.get(
        "https://api.stlouisfed.org/fred/series/observations",
        params={"series_id": series_id, "api_key": key, "file_type": "json",
                "sort_order": "desc", "limit": 10},
        timeout=TIMEOUT,
    )
    r.raise_for_status()
    obs = [o for o in r.json()["observations"] if o["value"] not in (".", "")]
    return float(obs[0]["value"]), float(obs[1]["value"]), obs[0]["date"]


def boc_latest_two(series_id):
    r = requests.get(
        f"https://www.bankofcanada.ca/valet/observations/{series_id}/json",
        params={"recent": 5}, timeout=TIMEOUT,
    )
    r.raise_for_status()
    obs = [o for o in r.json()["observations"] if o.get(series_id, {}).get("v")]
    obs.sort(key=lambda o: o["d"], reverse=True)
    return float(obs[0][series_id]["v"]), float(obs[1][series_id]["v"]), obs[0]["d"]


# Live quotes tried at run time (first one that works wins). ETFs are backups when
# the free plan doesn't include an index; the % change tracks the index closely.
LIVE_SYMBOLS = {
    "S&P 500": [("^GSPC", "S&P 500"), ("SPY", "S&P 500 (via SPY)")],
    "Nasdaq": [("^IXIC", "Nasdaq"), ("QQQ", "Nasdaq 100 (via QQQ)")],
    "VIX": [("^VIX", "VIX")],
    "WTI oil ($/bbl)": [("CLUSD", "WTI oil ($/bbl)"), ("USO", "Oil (via USO)")],
    "Natural gas ($/MMBtu)": [("NGUSD", "Natural gas ($/MMBtu)")],
    "USD/CAD": [("USDCAD", "USD/CAD")],
}
LIVE_KIND = {"USD/CAD": "fx", "VIX": "index", "S&P 500": "index", "Nasdaq": "index"}


def fmp_quote(symbol, key):
    r = requests.get(
        "https://financialmodelingprep.com/stable/quote",
        params={"symbol": symbol, "apikey": key}, timeout=TIMEOUT,
    )
    r.raise_for_status()
    q = r.json()[0]
    price = float(q["price"])
    prev = float(q.get("previousClose") or price - float(q.get("change", 0)))
    return price, prev, str(q.get("timestamp", ""))


def get_numbers(demo=False):
    """Returns {name: {"value", "prev", "kind", "asof"} or None if it failed}."""
    if demo:
        return {n: {"value": v, "prev": p, "kind": k, "asof": "sample"}
                for n, (v, p, k) in SAMPLE.items()}

    out = {}
    fred_key = os.getenv("FRED_API_KEY")
    fmp_key = os.getenv("FMP_API_KEY")

    for name, (sid, kind) in FRED_SERIES.items():
        try:
            if not fred_key:
                raise RuntimeError("no FRED_API_KEY")
            v, p, d = fred_latest_two(sid, fred_key)
            out[name] = {"value": v, "prev": p, "kind": kind, "asof": d}
        except Exception as e:
            print(f"  ! {name}: {safe_err(e)}", file=sys.stderr)
            out[name] = None

    for name, (sid, kind) in BOC_SERIES.items():
        try:
            v, p, d = boc_latest_two(sid)
            out[name] = {"value": v, "prev": p, "kind": kind, "asof": d}
        except Exception as e:
            print(f"  ! {name}: {safe_err(e)}", file=sys.stderr)
            out[name] = None

    for name, (choices, kind) in FMP_SYMBOLS.items():
        out[name] = None
        if not fmp_key:
            print(f"  ! {name}: no FMP_API_KEY", file=sys.stderr)
            continue
        for sym, label in choices:
            try:
                v, p, d = fmp_quote(sym, fmp_key)
                out[name] = {"value": v, "prev": p, "kind": kind, "asof": d, "label": label}
                break
            except Exception as e:
                print(f"  ! {name} ({sym}): {safe_err(e)}", file=sys.stderr)

    # Live quotes (as of the run time) replace the daily closes where the FMP plan allows.
    if fmp_key:
        for name, choices in LIVE_SYMBOLS.items():
            for sym, label in choices:
                try:
                    v, p, d = fmp_quote(sym, fmp_key)
                    if v <= 0 or p <= 0:
                        raise RuntimeError("empty quote")
                    kind = (out.get(name) or {}).get("kind") or LIVE_KIND.get(name, "price")
                    out[name] = {"value": v, "prev": p, "kind": kind, "asof": d, "label": label, "live": True}
                    break
                except Exception as e:
                    print(f"  (live {name} via {sym} unavailable: {safe_err(e, 80)})", file=sys.stderr)
    # The TSX, gold and Bitcoin quotes from FMP above are live too
    for name in FMP_SYMBOLS:
        if out.get(name):
            out[name]["live"] = True
    live = [n for n, d in out.items() if d and d.get("live")]
    print(f"  live quotes: {', '.join(live) if live else 'none'}")

    return out


# ---------------------------------------------------------------------------
# 3. FORMATTING THE NUMBERS TABLE
# ---------------------------------------------------------------------------
def fmt_value(v, kind):
    if kind == "rate":
        return f"{v:.2f}%"
    if kind == "fx":
        return f"{v:.4f}"
    return f"{v:,.2f}"


def fmt_change(v, p, kind):
    if kind == "rate":
        bps = (v - p) * 100
        return f"{'▲' if bps >= 0 else '▼'} {abs(bps):.0f} bps"
    pct = (v - p) / p * 100 if p else 0
    return f"{'▲' if pct >= 0 else '▼'} {abs(pct):.2f}%"


def numbers_table(nums):
    lines = ["| Market | Level | Change |", "|---|---|---|"]
    for name in ORDER:
        d = nums.get(name)
        if d is None:
            lines.append(f"| {name} | n/a | n/a |")
        else:
            lines.append(f"| {d.get('label', name)} | {fmt_value(d['value'], d['kind'])} | "
                         f"{fmt_change(d['value'], d['prev'], d['kind'])} |")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 4. ASKING CLAUDE TO WRITE THE BRIEF
# ---------------------------------------------------------------------------
PROMPT = """You are writing a daily morning market brief for finance students and
young professionals in Canada who are recruiting for investment banking,
consulting and equity research. Today is {today}.

Here are the latest market numbers, mostly live quotes as of this morning (about 11 AM ET)
compared with the previous close; yields are the last close. Use them exactly;
never invent or change a number:

{table}

Use web search to find out WHY the biggest moves happened and WHAT is scheduled
for today (economic data, Fed / Bank of Canada events, major earnings).
Also search for notable M&A and capital markets deals (acquisitions, mergers,
IPOs, big financings) announced in the last few days, especially Canadian deals
or very large global ones.
Prefer original sources (central banks, statistics agencies, company releases)
and reputable outlets. Write everything in your own words: do not copy
sentences from articles.

Write the brief in plain Markdown with exactly these sections:

## Sources
The web addresses of up to 12 search results the brief relies on, one per line, nothing
else. It comes first so it's never cut off.

## Headline
The day's biggest story in at most 9 words.

## Mood
One or two sentences on the overall tone (risk-on / risk-off, what led).

## What moved and why
Up to 3 stories. For each: a bold one-line title, a tag in brackets (one of
Stocks, Rates, Energy, Commodities, FX, Macro, Earnings, Canada, Crypto), then
"Why it happened:" and "Why it matters:" lines, one or two sentences each, then
an "In an interview:" line (one or two sentences a candidate could say out loud to
show they understand it: the driver, the link to valuation, deals or strategy, or
what to watch; never a recommendation to buy or sell), then a "Full story:" line followed by 3-4 short paragraphs (about 150-200 words in
total) for readers who want every detail: the background, what exactly happened
with the key numbers, who wins and loses, and what to watch next.

## Deals
Up to 3 notable M&A or capital markets deals from the last few days. For each,
a bullet starting with a bold "Type: buyer → target" (type is Acquisition,
Merger, IPO or Financing), the deal size, and one or two sentences on the logic.
Then a "Full story:" line followed by 2-3 short paragraphs (about 120-160 words)
covering the terms, the strategic rationale, valuation if reported, and what it
signals. Write "None" if you found none.

## Already out today
Economic data and scheduled events that already happened today before you are
writing (for example 8:30 AM ET releases like CPI or jobs, earnings released
before the open, or a central bank decision). One bullet each: time (ET), the
event, the actual result versus what was expected, then one short sentence on
what it means. Format: "8:30 AM: US October CPI. 2.9% vs 3.0% expected. Cooler
inflation keeps a December rate cut in play." Write "None" if nothing came out.

## What's coming today
Only events still AHEAD of the time you are writing (later today, ET). If
nothing else is scheduled today, list the most important events for the next
few days and put the day in the time (e.g. "Thu 8:30 AM"). Bullets: time, the
event, and why it matters in a few words. Never list something that already
happened; that goes in "Already out today".

## Canada corner
2-4 short bullets. Always include at least 2: the TSX, Bank of Canada, the
loonie, Canadian data or a notable Canadian company. If you have no figure for
one of these, write about another.

## Research desk
Company spotlight, written the way an equity research analyst would frame the
debate. Pick ONE public company that was in today's news (ideally one from the
stories or deals above; Canadian or US). Use exactly these lines:
Company: Name (TICKER)
What it does: one plain sentence.
Bull case: 2 bullets, the strongest arguments an optimistic analyst would make.
Bear case: 2 bullets, the strongest arguments a skeptic would make.
Metric to watch: the one number that would settle the debate, and why.
Analyst question: one question an analyst would ask management.
Only use facts and figures you found in your sources. Never give a rating, a
price target, or a buy, sell or hold view; present both sides evenly.

## Sector in focus
Sector: the sector most in the news today.
Read: 2-3 sentences on what's driving it right now and the two metrics analysts
covering that sector watch most closely.

## Around the world
Three bullets, each starting with the region or market and a colon: one for
Europe, one for Asia, and one for another market or asset class (commodities,
FX, emerging markets or crypto). Say what moved and why in 1-2 sentences each.
If you can't confirm what a region's markets did, use another region or market
that you can confirm.

## The takeaway
Four short interview lines, one for each type of candidate, each 1-2 sentences.
Always write all four, based on the stories above:
- Investment Banking: the deal, financing or valuation angle on today's biggest story.
- Markets: start with "If someone asks you about markets today:" and give the market view.
- Consulting: the strategic or business angle on today's biggest story, e.g. what a
  company should do or what it means for an industry.
- Accounting: the accounting or audit angle, e.g. how a deal, write-down or
  earnings item would be accounted for, or what an auditor would focus on.


Rules: keep everything except the full stories under 750 words, plain language,
no hype, no buy/sell recommendations. Do not repeat the numbers table. Don't comment on data timing.
Readers only see the finished brief, so never write about the brief, your sources
or what you couldn't find or confirm. Leave that point out instead. Finish every
section: if space is tight, shorten the full stories.
"""


# The most each Claude reply may use, hidden thinking included. Only what's used is billed.
WRITE_MAX_TOKENS = 24000
FORMAT_MAX_TOKENS = 16000
MAX_RESUMES = 3  # how often to ask Claude to carry on after it pauses in the middle of its research


def check_finished(res, what, problems):
    """Log how much of the limit a reply used, and record a problem if it stopped before the end."""
    used = (res.get("usage") or {}).get("output_tokens")
    if used:
        print(f"  {what}: {used} output tokens")
    stop = res.get("stop_reason")
    if stop == "max_tokens":
        problems.append(f"{what} hit the length limit, so the end may be missing.")
    elif stop not in (None, "end_turn", "tool_use", "stop_sequence"):
        problems.append(f"{what} stopped early ({stop}), so part of it may be missing.")


# Publisher names for sites the brief often uses. Any other site shows the name in its page title, or its address
PUBLISHERS = {
    "reuters.com": "Reuters", "bloomberg.com": "Bloomberg", "bnnbloomberg.ca": "BNN Bloomberg", "cnbc.com": "CNBC",
    "cnn.com": "CNN", "wsj.com": "The Wall Street Journal", "ft.com": "Financial Times", "apnews.com": "AP News",
    "finance.yahoo.com": "Yahoo Finance", "yahoo.com": "Yahoo", "marketwatch.com": "MarketWatch", "barrons.com": "Barron's",
    "theglobeandmail.com": "The Globe and Mail", "financialpost.com": "Financial Post", "cbc.ca": "CBC",
    "bbc.com": "BBC", "bbc.co.uk": "BBC", "nytimes.com": "The New York Times", "economist.com": "The Economist",
    "investing.com": "Investing.com", "seekingalpha.com": "Seeking Alpha", "stocktitan.net": "Stock Titan",
    "globenewswire.com": "GlobeNewswire", "newswire.ca": "CNW", "prnewswire.com": "PR Newswire", "businesswire.com": "Business Wire",
    "federalreserve.gov": "Federal Reserve", "bankofcanada.ca": "Bank of Canada", "statcan.gc.ca": "Statistics Canada",
    "bls.gov": "US Bureau of Labor Statistics", "bea.gov": "US Bureau of Economic Analysis", "sec.gov": "US SEC",
    "ecb.europa.eu": "European Central Bank", "tradingeconomics.com": "Trading Economics",
}
MAX_SOURCES = 30


def link_key(url):
    """The same page with "www", a tracking code or a #section counts once. None if it isn't a web address."""
    try:
        u = urlsplit(str(url).strip())
        host = (u.hostname or "").lower()
    except ValueError:
        return None
    if u.scheme not in ("http", "https") or "." not in host:
        return None
    query = "&".join(q for q in u.query.split("&") if q and not re.match(r"utm_|[fg]clid=", q))
    return host.removeprefix("www."), u.path.rstrip("/"), query


def page_date(age, today):
    """A search result's date ("April 30, 2026" or "3 days ago") as 2026-04-30. Empty if it's missing or unclear."""
    t = re.sub(r"\s+", " ", str(age or "")).strip()
    m = re.match(r"^(\d+|an?) (minute|hour|day|week)s? ago$", t, re.I)
    d = None
    if m:
        n = int(m.group(1)) if m.group(1).isdigit() else 1
        d = today - dt.timedelta(days=n * {"day": 1, "week": 7}.get(m.group(2).lower(), 0))
    else:
        for text, fmt in ((t, "%B %d, %Y"), (t, "%b %d, %Y"), (t[:10], "%Y-%m-%d")):
            try:
                d = dt.datetime.strptime(text, fmt).date()
                break
            except ValueError:
                pass
    return d.isoformat() if d and d <= today else ""


def make_source(result, today):
    """One line of the Sources list, built only from what the search returned."""
    url = str(result["url"]).strip()
    host = link_key(url)[0]
    title = re.sub(r"\s+", " ", html.unescape(str(result.get("title") or ""))).strip()
    name = next((PUBLISHERS[k] for k in sorted(PUBLISHERS, key=len, reverse=True) if host == k or host.endswith("." + k)), "")
    # "Stocks slide - The Manila Times" on manilatimes.net: the last part is the publisher
    parts = host.split(".")
    site = parts[-3] if len(parts) > 2 and parts[-2] in ("co", "com", "gc", "gov", "org") else parts[-2]
    squash = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())
    m = re.match(r"^(.+?)\s+[|\u2013\u2014-]\s+([^|\u2013\u2014]{2,40})$", title)
    if m:
        last = squash(m.group(2))
        if last and (squash(site) in last or last in squash(host) or last == squash(name)):
            title, name = m.group(1), name or m.group(2)
    return {"publisher": name or host, "title": title or name or host, "url": url, "date": page_date(result.get("page_age"), today)}


# The address list at the top of Claude's reply, up to the next heading. It's read, then removed
SOURCES_RE = re.compile(r"^#{1,3}[ \t]*Sources\b.*?(?=^#{1,3}[ \t]|\Z)", re.M | re.S | re.I)


def story_key(title):
    return re.sub(r"[^a-z0-9]", "", re.sub(r"\[[^\]]*\]", "", str(title or "")).lower())


def reply_pieces(blocks):
    """(text, citations) for each piece of Claude's reply. What it writes after a search starts on a new line."""
    out, searched = [], False
    for b in blocks:
        if b.get("type") != "text":
            searched = True
            continue
        out.append((("\n\n" if searched and out else "") + (b.get("text") or ""), b.get("citations") or []))
        searched = False
    return out


def collect_sources(blocks, today):
    """The pages the brief used. Returns (sources, {story title: its links}).

    Every link, title and date comes from Claude's web search results, never from text the AI typed. A result counts as
    used if the API attached it to a sentence as a citation, or if the AI put its address in the Sources list.
    """
    found = {}
    for b in blocks:
        results = b.get("content") if b.get("type") == "web_search_tool_result" else None
        for x in results if isinstance(results, list) else []:  # a failed search has an error here instead of a list
            k = link_key(x.get("url")) if isinstance(x, dict) and x.get("type") == "web_search_result" else None
            if k:
                found.setdefault(k, x)

    text, used, cited = "", [], []
    for t, citations in reply_pieces(blocks):
        start = len(text) + len(t) - len(t.lstrip())
        for c in citations:
            k = link_key(c.get("url"))
            if k in found:
                used.append(k)
                cited.append((start, k))
        text += t
    listed = SOURCES_RE.search(text)
    for url in re.findall(r"https?://[^\s<>\]\"]+", listed.group(0) if listed else ""):
        k = next((k for k in map(link_key, (url, url.rstrip(").,;*"))) if k in found), None)
        if k:
            used.append(k)
    used = list(dict.fromkeys(used))[:MAX_SOURCES]
    sources = {k: make_source(found[k], today) for k in used}

    # Which story each citation sits in: the last bold title above it, inside "What moved and why"
    stories = {}
    sec = re.search(r"^#{1,3}\s*(?:\d+\.\s*)?What moved.*?$(.*?)(?=^#{1,3}\s|\Z)", text, re.M | re.S | re.I)
    if sec:
        titles = [(m.start() + sec.start(1), story_key(m.group(1)))
                  for m in re.finditer(r"^(?:[-*\u2022]\s+|\d+\.\s+)?\*\*(.+?)\*\*", sec.group(1), re.M)
                  if not re.match(r"(?:why it|full story|in an interview)", m.group(1), re.I)]
        for pos, k in cited:
            above = [t for at, t in titles if at <= pos < sec.end()]
            if above and k in sources and sources[k]["url"] not in stories.setdefault(above[-1], []):
                stories[above[-1]].append(sources[k]["url"])
    return list(sources.values()), stories


def add_sources(d, sources, stories):
    """Put the real links on one level's brief. A story whose title was reworded simply gets no link of its own."""
    d["sources"] = sources
    for st in d.get("stories") or []:
        st["sources"] = stories.get(story_key(st.get("title")), [])


def stream_claude(key, body):
    """Ask Claude and put the reply back together as it arrives. Returns the same thing a request that isn't streamed would.
    A long write can take more than 10 minutes, and without streaming nothing is sent until it's done, so the wait times out.
    Streaming keeps sending, so the timeout is for silence, not for the whole reply."""
    import json
    res, typed = None, {}
    with requests.post(
        "https://api.anthropic.com/v1/messages",
        headers={"x-api-key": key, "anthropic-version": "2023-06-01",
                 "content-type": "application/json"},
        json={**body, "stream": True}, stream=True, timeout=(30, 300),
    ) as r:
        if r.status_code != 200:
            raise RuntimeError(f"Claude API error {r.status_code}: {r.text[:500]}")
        for line in r.iter_lines():
            if not line.startswith(b"data:"):
                continue
            e = json.loads(line[5:])
            kind = e.get("type")
            if kind == "message_start":
                res = e["message"]
            elif kind == "content_block_start":
                res["content"].append(e["content_block"])
            elif kind == "content_block_delta":
                block, d = res["content"][e["index"]], e["delta"]
                if d["type"] == "input_json_delta":  # a search's words come as bits of JSON, read when the block is done
                    typed[e["index"]] = typed.get(e["index"], "") + d["partial_json"]
                elif d["type"] == "citations_delta":
                    block["citations"] = (block.get("citations") or []) + [d["citation"]]
                elif d["type"] == "signature_delta":
                    block["signature"] = d["signature"]
                elif d["type"] in ("text_delta", "thinking_delta"):
                    part = d["type"][:-len("_delta")]
                    block[part] = block.get(part, "") + d[part]
            elif kind == "content_block_stop" and typed.get(e["index"]):
                res["content"][e["index"]]["input"] = json.loads(typed[e["index"]])
            elif kind == "message_delta":
                res.update({k: v for k, v in e["delta"].items() if v is not None})
                res["usage"] = {**(res.get("usage") or {}), **(e.get("usage") or {})}
            elif kind == "error":
                raise RuntimeError(f"Claude API error while writing: {str(e.get('error'))[:300]}")
            elif kind == "message_stop":
                return res
    raise RuntimeError("Claude's reply broke off before the end.")


def write_with_claude(table, today, problems):
    """Research and write the brief. Returns (text, sources, the links each story used), or None without an API key."""
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key:
        return None
    body = {
        "model": MODEL,
        "max_tokens": WRITE_MAX_TOKENS,
        "tools": [{"type": WEB_SEARCH_TOOL, "name": "web_search", "max_uses": int(os.getenv("BRIEF_MAX_SEARCHES", "5"))}],
        "messages": [{"role": "user", "content": PROMPT.format(today=today, table=table)}],
    }
    blocks, used = [], 0
    for _ in range(MAX_RESUMES + 1):
        res = stream_claude(key, body)
        blocks += res.get("content", [])
        used += (res.get("usage") or {}).get("output_tokens") or 0
        if res.get("stop_reason") != "pause_turn":
            break
        # A long search can pause. Sending the reply back unchanged makes Claude carry on from there
        body = {**body, "messages": body["messages"] + [{"role": "assistant", "content": res.get("content", [])}]}
        if (res.get("container") or {}).get("id"):
            body["container"] = res["container"]["id"]
    check_finished({**res, "usage": {"output_tokens": used}}, "The written brief", problems)
    sources, stories = collect_sources(blocks, dt.date.today())
    text = "".join(t for t, _ in reply_pieces(blocks))
    return SOURCES_RE.sub("", text).strip(), sources, stories


CITE_RE = re.compile(r"</?cite[^>]*>", re.I)


def clean_text(v):
    """Remove citation tags and stray markup the model sometimes adds."""
    if isinstance(v, str):
        return re.sub(r"\s{2,}", " ", CITE_RE.sub("", v)).strip()
    if isinstance(v, list):
        return [clean_text(x) for x in v]
    if isinstance(v, dict):
        return {k: clean_text(x) for k, x in v.items()}
    return v


def parse_brief(text):
    """Pull the JSON object out of Claude's reply. Returns a dict, or None."""
    import json
    if not text:
        return None
    t = re.sub(r"```(?:json)?", "", text)
    t = CITE_RE.sub("", t)
    dec = json.JSONDecoder(strict=False)
    d = None
    for m in re.finditer(r"\{", t):  # try each '{' until one parses as a full object
        try:
            obj, _ = dec.raw_decode(t[m.start():])
        except Exception:
            continue
        if isinstance(obj, dict) and ("stories" in obj or "mood" in obj or "headline" in obj):
            d = obj
            break
    if d is None:
        return None
    d = clean_text(d)
    d.setdefault("headline", "Today's markets")
    for k in ("stories", "calendar", "canada", "sources", "deals", "results"):
        if not isinstance(d.get(k), list):
            d[k] = []
    return d


def looks_like_json(text):
    return bool(text) and "{" in text and ('"headline"' in text or '"stories"' in text)


# ---- the AI sometimes describes a gap ("not included in the brief", "I could not confirm...") instead of leaving it out.
# These find such sentences, so they're removed and never shown as news. Real lines from past days are in tests/.
_NOT = r"(?:not|n[o']t|n\u2019t)"
_DATA = (r"(?:levels?|figures?|numbers?|data|details?|moves?|closes?|closing|quotes?|lines?|sections?|information|estimates|sizes?|"
         r"values?|raise|results|commentary|takeaways?)")
META_RES = [re.compile(x, re.I) for x in (
    # about the brief itself
    r"\bthe brief(?=['\u2019]s\b|\s*[;,.:)]|\s*$|\s+(?:is|are|was|were|does|did|has|had|lists?|gives?|says?|mentions?|includes?|only|itself|above|below)\b)",
    r"\blisted (?:above|below)\b|\bsee the .{0,40}\babove\W*$|\bcalendar entries\b|\bno view is offered\b",
    # about its sources. "Sources familiar with the talks" are real news
    r"\b(?:in|from|by) (?:my|the|any|available|these) (?:available )?sources\b(?! (?:familiar|close|said))",
    r"\b(?:confirmed|verified|found) (?:from|in|by) (?:\w+ )?sources\b",
    r"\b(?:my|the) sources (?:I\b|(?:did|do)(?: not|n['\u2019]t)\b)",
    # "I could not confirm", "I didn't find". Opinions such as "I don't see the Fed cutting" stay
    rf"\bI (?:could|can|did|do|was|have|am) ?{_NOT} (?:been |be )?(?:able to )?(?:confirm|verify|find|found|locate|access|guess|have (?:any |enough |the )?(?:data|information|figures|access))\b",
    r"\bI(?: was|['\u2019]m| am) unable to\b|\bI won['\u2019]t guess\b|\b(?:I )?found no confirmed\b|^(?:could not|unable to) (?:confirm|verify|find)\b",
    r"^no (?:confirmed|verified|reliable) .*\bfound\b",
    # "The TSX level was not available this morning". With a real reason ("because of the shutdown") it's news
    rf"\b{_DATA}\b(?:\W+\w+){{0,7}}?\W+(?:(?:was|were|is|are|could) ?)?(?:{_NOT} (?:yet |be )?(?:available|found|provided|included|supplied|specified|confirmed)|unavailable)\b(?!.*\b(?:because|due to|until|amid|after)\b)",
)]
EMPTY_RE = re.compile(r"[\W_]*(?:n/?a|none|null|tbd|tba|unknown|placeholder|not (?:available|included|provided|found|applicable|specified))?[\W_]*", re.I)
SENTENCE_RE = re.compile(r"(?<=[.!?])(?<!\b[A-Z]\.)[\"')\u2019\u201d]*\s+(?=[\"'(\u2018\u201c]?[A-Z0-9])")


def is_meta(sentence):
    """True if a sentence is about the brief or what couldn't be found, not about the markets."""
    return bool(EMPTY_RE.fullmatch(sentence)) or any(rx.search(sentence.strip(" \"'\u201c\u201d")) for rx in META_RES)


def drop_meta(text):
    """Take out the sentences that are about the brief itself. Text with none of those comes back exactly as it was."""
    if not isinstance(text, str) or EMPTY_RE.fullmatch(text):
        return ""
    cuts = [0] + [m.end() for m in SENTENCE_RE.finditer(text)] + [len(text)]
    parts = [text[a:b] for a, b in zip(cuts, cuts[1:])]
    kept = [x for x in parts if not is_meta(x)]
    return text if len(kept) == len(parts) else "".join(kept).strip()


TAKEAWAYS = {"takeaway": "The Markets interview line: the market view",
             "takeaway_ib": "The Investment Banking interview line: the deal, financing or valuation angle",
             "takeaway_consulting": "The Consulting interview line: the strategy or business angle",
             "takeaway_accounting": "The Accounting interview line: the accounting or audit angle"}


def tidy_brief(d):
    """A copy of the brief without anything that isn't news. A section with nothing left is hidden by the page."""
    if not isinstance(d, dict):
        return d
    d = dict(d)

    def rows(key, need, clean):
        out = []
        for x in d.get(key) if isinstance(d.get(key), list) else []:
            if isinstance(x, dict):
                x = dict(x, **{k: drop_meta(x.get(k)) for k in clean if x.get(k)})
                if all(x.get(k) for k in need):
                    out.append(x)
        d[key] = out
        return out

    d["headline"] = drop_meta(d.get("headline")) or "Today's markets"
    d["mood"] = drop_meta(d.get("mood"))
    for st in rows("stories", ("title",), ("title", "why_happened", "why_matters", "interview", "full")):
        if not st.get("why_matters"):  # the interview line says why it matters too
            st["why_matters"], st["interview"] = st.get("interview") or st.get("why_happened") or "", ""
            if st["why_matters"] == st.get("why_happened"):
                st["why_happened"] = ""
    d["stories"] = [st for st in d["stories"] if st["why_matters"]]
    for x in rows("deals", ("buyer",), ("buyer", "target", "value", "why", "full")):
        x["value"] = x.get("value") or "Undisclosed"
    rows("results", ("event",), ("event", "actual", "expected", "why"))
    for c in rows("calendar", ("event",), ("event", "why")):  # "(dates to confirm)" reads like a note to self
        c["time"] = re.sub(r"\([^)]*\bconfirm(?:ed)?\)", "(expected)", c.get("time") or "")
    note = d.get("calendar_note") or ""
    d["calendar_note"] = note if drop_meta(note) == note else ""  # it only shows when the calendar is empty
    d["canada"] = [t for t in map(drop_meta, d.get("canada") if isinstance(d.get("canada"), list) else []) if t]
    rows("world", ("region", "text"), ("text",))
    rows("glossary", ("term", "meaning"), ("meaning",))
    rd = d.get("research") if isinstance(d.get("research"), dict) else {}
    rd = dict(rd, **{k: [t for t in map(drop_meta, rd.get(k) or []) if t] for k in ("bull", "bear")},
              **{k: drop_meta(rd.get(k)) for k in ("company", "ticker", "what", "metric", "question")})
    d["research"] = rd if rd["company"] and rd["bull"] and rd["bear"] else {}  # always both sides, or nothing
    sec = d.get("sector") if isinstance(d.get("sector"), dict) else {}
    d["sector"] = dict(sec, read=drop_meta(sec.get("read")))
    for k in TAKEAWAYS:
        d[k] = drop_meta(d.get(k))
    if not isinstance(d.get("sources"), list):
        d["sources"] = []
    return d


LEVELS = ["intern", "analyst", "partner"]
LEVEL_NAMES = {"intern": "Intern", "analyst": "Analyst", "partner": "Partner"}
LEVEL_REWRITE = {
    "intern": ("Rewrite this market brief for complete beginners (the 'Intern' level): students new to "
               "markets. Use plain, friendly language and short sentences. The first time a finance term "
               "appears, explain it in a few words in brackets, e.g. 'yields (the interest rate on bonds)'. "
               "Focus on what happened and why it matters to everyday people and new investors. Keep the "
               "same stories, deals, numbers and facts; don't add new facts. Also fill 'glossary' with 4-6 "
               "key terms from today's brief and a one-sentence plain-English meaning for each."),
    "analyst": ("Copy this market brief into the publish_brief tool. Keep the wording and facts; don't add "
                "anything."),
    "partner": ("Rewrite this market brief for experienced finance professionals (the 'Partner' level). Be "
                "concise and technical; don't explain basic terms. In each 'why it matters', add the "
                "second-order effects: implications for valuation multiples, rates and credit spreads, "
                "sector positioning, and deal or financing activity. Keep the same stories, deals, numbers "
                "and facts; don't invent new data. Leave glossary empty."),
}


BRIEF_SCHEMA = {
    "type": "object",
    "properties": {
        "headline": {"type": "string"},
        "mood": {"type": "string"},
        "stories": {"type": "array", "items": {"type": "object", "properties": {
            "tag": {"type": "string"}, "title": {"type": "string"},
            "why_happened": {"type": "string"}, "why_matters": {"type": "string"},
            "interview": {"type": "string", "description": "The 'In an interview' line: 1-2 sentences to say out loud"},
            "full": {"type": "string", "description": "The full story: 3-4 paragraphs separated by blank lines"}},
            "required": ["title", "why_matters"]}},
        "deals": {"type": "array", "items": {"type": "object", "properties": {
            "type": {"type": "string"}, "buyer": {"type": "string"}, "target": {"type": "string"},
            "value": {"type": "string"}, "why": {"type": "string"},
            "full": {"type": "string", "description": "The full story: 2-3 paragraphs separated by blank lines"}},
            "required": ["buyer"]}},
        "calendar": {"type": "array", "items": {"type": "object", "properties": {
            "time": {"type": "string"}, "event": {"type": "string"}, "why": {"type": "string"}},
            "required": ["event"]}},
        "calendar_note": {"type": "string"},
        "results": {"type": "array", "description": "Data and events already released today, with actual vs expected",
            "items": {"type": "object", "properties": {
            "time": {"type": "string"}, "event": {"type": "string"},
            "actual": {"type": "string", "description": "The actual figure, short, e.g. '2.9% y/y'"},
            "expected": {"type": "string", "description": "The forecast, short, e.g. '3.0%'; empty if none"},
            "why": {"type": "string", "description": "One short sentence on what it means"}},
            "required": ["event"]}},
        "canada": {"type": "array", "items": {"type": "string"}},
        "glossary": {"type": "array", "items": {"type": "object", "properties": {
            "term": {"type": "string"}, "meaning": {"type": "string"}}, "required": ["term", "meaning"]}},
        "research": {"type": "object", "description": "The Research desk company spotlight", "properties": {
            "company": {"type": "string"}, "ticker": {"type": "string"}, "what": {"type": "string"},
            "bull": {"type": "array", "items": {"type": "string"}}, "bear": {"type": "array", "items": {"type": "string"}},
            "metric": {"type": "string"}, "question": {"type": "string"}}},
        "sector": {"type": "object", "properties": {"name": {"type": "string"}, "read": {"type": "string"}}},
        "world": {"type": "array", "items": {"type": "object", "properties": {
            "region": {"type": "string"}, "text": {"type": "string"}}, "required": ["region", "text"]}},
        **{k: {"type": "string", "description": v + ". 1-2 sentences about the markets, never empty"} for k, v in TAKEAWAYS.items()},
    },
    "required": ["headline", "mood", "stories", *TAKEAWAYS],
}


def fill_takeaways(d, level, key):
    """Write any interview line that's still missing, from the stories. One short extra call, only on days it's needed."""
    missing = [k for k in TAKEAWAYS if not d.get(k)]
    if not missing or not d.get("stories"):
        return
    facts = "\n".join(f"- {st['title']}. {st.get('why_happened', '')} {st['why_matters']}" for st in d["stories"])
    reader = {"intern": "a beginner, in plain words", "partner": "an experienced professional"}.get(level, "a finance student")
    try:
        r = requests.post("https://api.anthropic.com/v1/messages",
                          headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                          json={"model": FAST_MODEL, "max_tokens": 4000,
                                "tools": [{"name": "interview_lines", "description": "Save the interview lines.", "input_schema": {
                                    "type": "object", "required": missing,
                                    "properties": {k: {"type": "string", "description": TAKEAWAYS[k]} for k in missing}}}],
                                "tool_choice": {"type": "tool", "name": "interview_lines"},
                                "messages": [{"role": "user", "content":
                                    f"Write each interview line for {reader}: 1-2 sentences a candidate could say out loud about "
                                    "today's markets. Use only the facts below. Never recommend buying or selling, and never "
                                    "mention this text or what it leaves out.\n\n" + facts}]}, timeout=120)
        if r.status_code != 200:
            raise RuntimeError(f"Claude API error {r.status_code}")
        new = next((b.get("input") or {} for b in r.json().get("content", []) if b.get("type") == "tool_use"), {})
        for k in missing:
            d[k] = drop_meta(clean_text(new.get(k)))
    except Exception as e:  # the page hides a line that's missing, so the brief still goes out
        print(f"  ! couldn't write the missing interview lines: {safe_err(e)}", file=sys.stderr)


def structure_brief(md, level="analyst", problems=None):
    """Second step: turn the written brief into the app's format, rewritten for one level.
    A forced tool call means the reply always comes back as a valid object."""
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key or not md:
        return None
    body = {
        "model": FAST_MODEL, "max_tokens": FORMAT_MAX_TOKENS,
        "tools": [{"name": "publish_brief",
                   "description": "Publish the morning brief to the app.",
                   "input_schema": BRIEF_SCHEMA}],
        "tool_choice": {"type": "tool", "name": "publish_brief"},
        "messages": [{"role": "user", "content":
            LEVEL_REWRITE.get(level, LEVEL_REWRITE["analyst"]) + " "
            "Put each story's and deal's 'Full story' text in its full field (rewritten for the same "
            "audience), keeping the paragraph breaks. Use plain text only (no citation tags, HTML or markdown). "
            "Leave deals empty if the brief says none. If nothing is scheduled, leave calendar empty. "
            "Always fill all four interview lines: if the brief doesn't have one, write it from its stories. "
            "Readers never see the original, so never write about the brief, its sections or sources, or what "
            "is missing, cut off or not confirmed. Leave that field or item out instead. Put the 'Already out today' items in results "
            "(leave it empty if none) and only future events in calendar. Fill research, sector and world from the "
            "Research desk, Sector in focus and Around the world sections (keep both bull and bear sides, no rating).\n\n" + CITE_RE.sub("", md)}],
    }
    r = requests.post("https://api.anthropic.com/v1/messages",
                      headers={"x-api-key": key, "anthropic-version": "2023-06-01",
                               "content-type": "application/json"},
                      json=body, timeout=300)
    if r.status_code != 200:
        raise RuntimeError(f"Claude API error {r.status_code}: {r.text[:300]}")
    res = r.json()
    check_finished(res, f"The {LEVEL_NAMES[level]} version", problems if problems is not None else [])
    for blk in res.get("content", []):
        if blk.get("type") == "tool_use":
            d = tidy_brief(clean_text(blk.get("input") or {}))
            fill_takeaways(d, level, key)
            return d
    return None


def parse_markdown_brief(md):
    """Backup that needs no AI: split the written brief by its fixed headings."""
    if not md or "## " not in md:
        return None
    md = CITE_RE.sub("", md)
    secs, cur = {}, None
    for raw in md.splitlines():
        line = raw.strip()
        h = re.match(r"^#{1,3}\s*(?:\d+\.\s*)?(.+?)\s*#*$", line)
        if h:
            cur = h.group(1).strip().lower()
            secs[cur] = []
        elif cur is not None and line:
            secs[cur].append(line)

    def get(*keys):
        for k, v in secs.items():
            if any(x in k for x in keys):
                return v
        return []

    def plain(t):
        t = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r"\1", t)
        return re.sub(r"\*\*|__|^[-*•]\s+|^#+\s*", "", t).strip()

    d = {"headline": plain((get("headline") or ["Today's markets"])[0]),
         "mood": " ".join(plain(x) for x in get("mood")),
         "stories": [], "deals": [], "calendar": [], "calendar_note": "", "canada": [], "results": [],
         "takeaway": "", "sources": [], "research": {}, "sector": {}, "world": []}

    st = None
    infull = False
    for line in get("what moved"):
        low = plain(line).lower()
        if low.startswith("full story"):
            infull = True
            rest = plain(line).split(":", 1)[-1].strip()
            if st is not None and rest:
                st["full"] = (st.get("full", "") + "\n\n" + rest).strip()
            continue
        if infull and st is not None and not line.startswith("**"):
            st["full"] = (st.get("full", "") + "\n\n" + plain(line)).strip()
            continue
        infull = False
        if low.startswith("why it happened"):
            if st: st["why_happened"] = plain(line).split(":", 1)[-1].strip()
        elif low.startswith("why it matters"):
            if st: st["why_matters"] = plain(line).split(":", 1)[-1].strip()
        elif low.startswith("in an interview"):
            if st: st["interview"] = plain(line).split(":", 1)[-1].strip()
        elif line.startswith("**") or line[:1] in "-*•" or not st:
            tag = re.search(r"\[([A-Za-z &]+)\]", line)
            title = plain(re.sub(r"\[[A-Za-z &]+\]", "", line)).rstrip(" -–—:")
            st = {"tag": tag.group(1).strip() if tag else "Markets", "title": title,
                  "why_happened": "", "why_matters": ""}
            d["stories"].append(st)
    d["stories"] = [x for x in d["stories"] if x["title"]][:3]

    infull = False
    for line in get("deals"):
        t = plain(line)
        if not t or t.lower().startswith("none"):
            continue
        if t.lower().startswith("full story"):
            infull = True
            rest = t.split(":", 1)[-1].strip()
            if d["deals"] and rest:
                d["deals"][-1]["full"] = (d["deals"][-1].get("full", "") + "\n\n" + rest).strip()
            continue
        if infull and d["deals"] and not re.match(r"^[-*•]?\s*\*\*", line):
            d["deals"][-1]["full"] = (d["deals"][-1].get("full", "") + "\n\n" + t).strip()
            continue
        infull = False
        bold = re.match(r"^[-*•]?\s*\*\*(.+?)\*\*[\s:.\-–—]*(.*)$", line)
        head, rest = (bold.group(1), bold.group(2)) if bold else (t, "")
        typ = "Deal"
        if ":" in head and len(head.split(":", 1)[0]) < 20:
            typ, head = [x.strip() for x in head.split(":", 1)]
        val = re.search(r"((?:US|C|CA)?\$\s?[\d.,]+\s?(?:billion|million|B|M|bn|mm)?)", t)
        buyer, target = plain(head), ""
        if "→" in buyer:
            buyer, target = [x.strip() for x in buyer.split("→", 1)]
        d["deals"].append({"type": typ, "buyer": buyer, "target": target,
                           "value": val.group(1) if val else "Undisclosed", "why": plain(rest)})
    d["deals"] = d["deals"][:3]

    for line in get("coming", "calendar", "on deck"):
        t = plain(line)
        if not t:
            continue
        m = re.match(r"^(.{1,28}?(?:AM|PM|ET|open|close|day|Today|Mon|Tue|Wed|Thu|Fri)[^:]*):\s*(.+)$", t, re.I)
        when, rest = (m.group(1), m.group(2)) if m else ("", t)
        parts = re.split(r"\s+[—–-]\s+|\.\s+", rest, maxsplit=1)
        d["calendar"].append({"time": when.strip(), "event": parts[0].strip().rstrip("."),
                              "why": parts[1].strip() if len(parts) > 1 else ""})
    if len(d["calendar"]) == 1 and not d["calendar"][0]["time"] and "nothing" in d["calendar"][0]["event"].lower():
        d["calendar_note"], d["calendar"] = d["calendar"][0]["event"], []

    d["canada"] = [plain(x) for x in get("canada") if plain(x)][:4]

    rd, mode = {"bull": [], "bear": []}, None
    for line in get("research desk"):
        t = plain(line); low = t.lower()
        m = re.match(r"^(company|what it does|bull case|bear case|metric to watch|analyst question)\s*:\s*(.*)$", t, re.I)
        if m:
            k, v = m.group(1).lower(), m.group(2).strip()
            if k == "company":
                mm = re.match(r"^(.*?)\s*\(([^)]+)\)\s*$", v)
                rd["company"], rd["ticker"] = (mm.group(1), mm.group(2)) if mm else (v, "")
            elif k == "what it does": rd["what"] = v
            elif k == "metric to watch": rd["metric"] = v
            elif k == "analyst question": rd["question"] = v
            mode = "bull" if k == "bull case" else "bear" if k == "bear case" else None
            if mode and v:
                rd[mode].append(v)
        elif mode and t:
            rd[mode].append(t)
    if rd.get("company"):
        d["research"] = rd
    for line in get("sector in focus"):
        t = plain(line)
        m = re.match(r"^(sector|read)\s*:\s*(.*)$", t, re.I)
        if m:
            d["sector"]["name" if m.group(1).lower() == "sector" else "read"] = m.group(2).strip()
        elif t and d["sector"].get("read"):
            d["sector"]["read"] += " " + t
    for line in get("around the world"):
        t = plain(line)
        m = re.match(r"^([^:]{2,30}):\s*(.+)$", t)
        if m:
            d["world"].append({"region": m.group(1).strip(), "text": m.group(2).strip()})

    for line in get("already out", "out today", "results"):
        t = plain(line)
        if not t or t.lower().rstrip(".") == "none":
            continue
        m = re.match(r"^(.{1,20}?(?:AM|PM|ET))[^:]*:\s*(.+)$", t, re.I)
        when, rest = (m.group(1), m.group(2)) if m else ("", t)
        parts = [x.strip() for x in re.split(r"\.\s+", rest, maxsplit=2)]
        d["results"].append({"time": when.strip(), "event": parts[0].rstrip("."),
                             "actual": parts[1].rstrip(".") if len(parts) > 1 else "", "expected": "",
                             "why": parts[2] if len(parts) > 2 else ""})
    d["results"] = d["results"][:5]

    for line in get("takeaway", "interview"):
        t = plain(line)
        low = t.lower()
        if low.startswith("consulting"):
            d["takeaway_consulting"] = t.split(":", 1)[-1].strip()
        elif low.startswith("accounting"):
            d["takeaway_accounting"] = t.split(":", 1)[-1].strip()
        elif low.startswith("investment banking"):
            d["takeaway_ib"] = t.split(":", 1)[-1].strip()
        elif low.startswith("ib") or low.startswith("markets") or "markets today" in low or not d["takeaway"]:
            d["takeaway"] = re.sub(r"^(?:ib\s*(?:&|and)\s*)?markets\s*:\s*", "", t, flags=re.I).strip()

    for line in get("sources"):
        for title, url in re.findall(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", line):
            d["sources"].append({"title": title, "url": url})

    return d if (d["stories"] or d["mood"]) else None


def sources_markdown(sources):
    """The Sources list for the email. Brackets would break the links, so they're swapped out."""
    out = ["## Sources"]
    for i, x in enumerate(sources, 1):
        title = str(x.get("title") or "Source").replace("[", "(").replace("]", ")")
        url = str(x.get("url") or "").replace("(", "%28").replace(")", "%29")
        out.append(f"{i}. [{title}]({url})" + (f", {x['publisher']}" if x.get("publisher") else ""))
    return out


def brief_markdown(d):
    """Turn the structured brief into Markdown."""
    out = ["## 1. The numbers", d.get("mood", ""), "", "## 2. What moved and why"]
    for st in d["stories"]:
        out += [f"**{st.get('title','')}**", f"Why it happened: {st.get('why_happened','')}",
                f"Why it matters: {st.get('why_matters','')}"]
        out.append("")
    if d["deals"]:
        out += ["## Deals"]
        for x in d["deals"]:
            who = x.get("buyer", "")
            if x.get("target"):
                who += f" → {x['target']}"
            out += [f"- **{x.get('type', 'Deal')}: {who}** ({x.get('value', 'Undisclosed')}). {x.get('why', '')}"]
        out.append("")
    if d.get("results"):
        out += ["## Already out today"]
        for r_ in d["results"]:
            exp = f" vs {r_['expected']} expected" if r_.get("expected") else ""
            out.append(f"- {r_.get('time', '')}: {r_.get('event', '')}. {r_.get('actual', '')}{exp}. {r_.get('why', '')}".strip())
        out.append("")
    out += ["## 3. What's coming today"]
    for c in d["calendar"]:
        out.append(f"- {c.get('time','')}: {c.get('event','')}. {c.get('why','')}".strip())
    if d.get("calendar_note"):
        out.append(d["calendar_note"])
    out += ["", "## 4. Canada corner"] + [f"- {x}" for x in d["canada"]]
    rd = d.get("research") or {}
    if rd.get("company"):
        out += ["", "## Research desk", f"**{rd.get('company')}** ({rd.get('ticker', '')}): {rd.get('what', '')}"]
        out += [f"- Bull: {x}" for x in rd.get("bull", [])] + [f"- Bear: {x}" for x in rd.get("bear", [])]
        if rd.get("metric"):
            out.append(f"Metric to watch: {rd['metric']}")
    if d.get("world"):
        out += ["", "## Around the world"] + [f"- {w.get('region')}: {w.get('text')}" for w in d["world"]]
    out += ["", "## 5. The takeaway", d.get("takeaway", "")]
    if d.get("takeaway_ib"):
        out.append(f"Investment banking angle: {d['takeaway_ib']}")
    if d.get("takeaway_consulting"):
        out.append(f"Consulting angle: {d['takeaway_consulting']}")
    if d.get("takeaway_accounting"):
        out.append(f"Accounting angle: {d['takeaway_accounting']}")
    if d["sources"]:
        out += [""] + sources_markdown(d["sources"])
    return "\n".join(out)


# ---------------------------------------------------------------------------
# 5. SAVING AND EMAILING
# ---------------------------------------------------------------------------
UP, DOWN, INK, GREY, LINE = "#0B6E4F", "#B54708", "#12161C", "#5B6270", "#E3E1DA"


def _inline(s):
    s = html.escape(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)",
               rf'<a href="\2" style="color:{UP};">\1</a>', s)
    return s


def md_to_html(md):
    """Small Markdown converter for the brief's headings, bullets, bold and links."""
    out, para, list_tag = [], [], None

    def flush_para():
        if para:
            out.append(f'<p style="margin:0 0 12px;line-height:1.5;">{"<br>".join(_inline(p) for p in para)}</p>')
            para.clear()

    def close_list():
        nonlocal list_tag
        if list_tag:
            out.append(f"</{list_tag}>")
            list_tag = None

    for raw in md.splitlines():
        line = raw.strip()
        bullet = re.match(r"^[-*•]\s+(.*)", line)
        number = re.match(r"^\d+[.)]\s+(.*)", line)
        if not line:
            flush_para(); close_list()
        elif line.startswith("#"):
            flush_para(); close_list()
            text = line.lstrip("#").strip()
            out.append(f'<h2 style="margin:24px 0 8px;font-size:17px;color:{INK};'
                       f'border-bottom:1px solid {LINE};padding-bottom:6px;">{_inline(text)}</h2>')
        elif line in ("---", "***"):
            flush_para(); close_list()
            out.append(f'<hr style="border:0;border-top:1px solid {LINE};margin:20px 0;">')
        elif bullet or number:
            flush_para()
            tag = "ul" if bullet else "ol"
            if list_tag != tag:
                close_list()
                out.append(f'<{tag} style="margin:0 0 12px;padding-left:20px;">')
                list_tag = tag
            out.append(f'<li style="margin:0 0 6px;line-height:1.5;">{_inline((bullet or number).group(1))}</li>')
        else:
            close_list()
            para.append(line)
    flush_para(); close_list()
    return "\n".join(out)


def numbers_html(nums):
    rows = []
    for i, name in enumerate(ORDER):
        d = nums.get(name)
        bg = "#FFFFFF" if i % 2 == 0 else "#F6F5F1"
        if d is None:
            level, chg, color = "n/a", "n/a", GREY
        else:
            level = fmt_value(d["value"], d["kind"])
            chg = fmt_change(d["value"], d["prev"], d["kind"])
            color = UP if chg.startswith("▲") else DOWN
        rows.append(
            f'<tr style="background:{bg};">'
            f'<td style="padding:7px 10px;font-weight:600;">{html.escape((d or {}).get("label", name))}</td>'
            f'<td style="padding:7px 10px;text-align:right;">{level}</td>'
            f'<td style="padding:7px 10px;text-align:right;font-weight:700;color:{color};">{chg}</td></tr>'
        )
    return (f'<table role="presentation" cellspacing="0" cellpadding="0" '
            f'style="width:100%;border-collapse:collapse;border:1px solid {LINE};font-size:14px;">'
            + "".join(rows) + "</table>")


def build_html(today, nums, written, demo):
    demo_note = (f'<p style="margin:0 0 12px;padding:8px 10px;background:#FFF4E5;'
                 f'color:{DOWN};font-size:13px;">Sample numbers (demo mode), not real market data.</p>'
                 if demo else "")
    return f"""<!doctype html><html><body style="margin:0;background:#F6F5F1;">
<div style="max-width:640px;margin:0 auto;font-family:Geist,Arial,Helvetica,sans-serif;color:{INK};font-size:15px;">
<div style="background:{INK};color:#FFFFFF;padding:20px 24px;">
<div style="font-size:12px;letter-spacing:1px;color:#B9BEC7;">MORNING BRIEF</div>
<div style="font-size:22px;font-weight:700;margin-top:4px;">{html.escape(today)}</div>
</div>
<div style="background:#FFFFFF;padding:20px 24px;">
{demo_note}
<h2 style="margin:0 0 10px;font-size:17px;">Markets at the close</h2>
{numbers_html(nums)}
{md_to_html(written)}
<p style="margin:24px 0 0;font-size:12px;color:{GREY};">For education only. Not investment advice.</p>
</div></div></body></html>"""


def send_email(subject, text, html_body=None):
    user = os.getenv("GMAIL_ADDRESS")
    pw = os.getenv("GMAIL_APP_PASSWORD")
    to = os.getenv("BRIEF_TO") or user
    if not (user and pw):
        print("  (email skipped: GMAIL_ADDRESS / GMAIL_APP_PASSWORD not set)")
        return
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = user
    msg["To"] = to
    msg.set_content(text)
    if html_body:
        msg.add_alternative(html_body, subtype="html")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ssl.create_default_context()) as s:
        s.login(user, pw)
        s.send_message(msg)
    print(f"  emailed to {to}")


# ---------------------------------------------------------------------------
# 6. THE WEBSITE (written to docs/, which GitHub Pages serves)
# ---------------------------------------------------------------------------
SITE_NAME = "Leveraged"
SOURCES_SHOWN = 6  # links listed on the page before "All 25 sources"
ASSETS_VERSION = "20270102d"  # same as ?v= in the pages in docs/. Change them all when an assets file changes

# Which numbers appear under each tab on the Today page
MARKET_TABS = [
    ("Stocks", ["S&P 500", "Nasdaq", "TSX", "VIX"]),
    ("Rates", ["US 10Y yield", "Canada 10Y yield"]),
    ("Commodities", ["WTI oil ($/bbl)", "Gold ($/oz)", "Natural gas ($/MMBtu)"]),
    ("FX & crypto", ["USD/CAD", "US dollar index", "Bitcoin"]),
]

SITE_CSS = """
/* Colours, type sizes, cards, lists, messages, buttons, header, tab bar and shared motion live in docs/assets/theme.css */
html{scroll-behavior:smooth}
/* the day: one column on a phone. On a computer the headline runs across and the rest sits in two columns */
.hero{margin:32px 0 0}
.hero .mood{max-width:62ch;margin:16px 0 0;text-wrap:pretty}
.ed{display:flex;align-items:center;gap:8px;min-height:44px;margin:4px 0 0;font-size:var(--t-sm);color:var(--muted)}
.ed a{display:inline-flex;align-items:center;min-height:44px;padding:0 8px;text-underline-offset:3px}
.note{font-size:var(--t-sm);color:var(--muted);margin:16px 0 0}
.sec{margin:var(--gap) 0 0;min-width:0}
.sech{display:flex;justify-content:space-between;align-items:baseline;gap:16px;margin:0 0 16px}
.sech h2{font-size:var(--t-lg);font-weight:600;margin:0}
.sech span{font-size:var(--t-sm);color:var(--muted)}
@media (min-width:1000px){
  .day{display:grid;grid-template-rows:auto auto 1fr;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:64px;row-gap:64px;align-items:start;margin:48px 0 0}
  .day>.full{grid-column:1/-1}
  .day .sec,.day .note,.day .hero{margin:0}
  .day>.tall{grid-row:span 2}  /* markets, with the stories and the interview line beside it */
  .hero .lv-title{max-width:20ch;font-size:72px;line-height:1}
}
/* streak: one quiet line under the header */
.nudge{display:flex;align-items:center;gap:8px;min-height:48px;color:var(--ink);text-decoration:none;transition:opacity var(--fast)}
.nudge .nf{flex:none;display:flex;color:var(--accent)}.nudge.ok .nf{color:var(--muted)}.nudge .nf svg{width:20px;height:20px}
.nudge .nt{font-weight:600}
.nudge .ng{margin-left:auto;display:flex;color:var(--muted)}
.go{flex:none;color:var(--muted)}
/* cards inside the full-screen sheets */
.deal,.timeline,.canada,.rd-bull,.rd-bear,.rd-box,.wrow,.gterm,.line,.card{background:var(--card);border-radius:var(--r)}
.deal,.timeline,.canada,.rd-bull,.rd-bear,.rd-box,.wrow,.gterm,.line,.card,.chk{padding:var(--pad)}
.deals,.world,.gloss,.rdesk,.rd-cases{display:flex;flex-direction:column;gap:8px}
/* small headings and captions */
.lbl,.rd-h,.wrow .wr{font-size:var(--t-sm);font-weight:600;color:var(--ink)}
.chg{font-size:var(--t-sm);font-weight:600;font-variant-numeric:tabular-nums;white-space:nowrap}
.chg{display:inline-block;color:var(--ink)}.chg.na{color:var(--muted)}
/* only the little arrow carries the colour. The number stays plain */
.chg.up::first-letter{color:var(--ok)}.chg.down::first-letter{color:var(--bad)}
/* the lead market: one big number and one plain line. Only its end dot is green or red */
.lead{display:block}
.lead-n{display:block;font-weight:600}
.lead-v{display:block;font-family:var(--font-display);font-weight:var(--w-display);font-size:min(var(--t-num),17vw);line-height:1;letter-spacing:-.01em}
.lead-c{display:flex;flex-wrap:wrap;align-items:center;gap:4px 16px;margin:4px 0 0;font-size:var(--t-sm);color:var(--muted);font-variant-numeric:tabular-nums}
.lead-c .chg{font-size:var(--t-md)}
.lead-g{display:block;width:100%;height:auto;margin:16px 0 0;overflow:visible;fill:none;stroke-linecap:round;stroke-linejoin:round}
.lead-g .ln{stroke:var(--ink);stroke-width:2;stroke-dasharray:1;animation:draw var(--slow) var(--ease) backwards}
.lead-g .pt{fill:var(--muted)}
.lead-g .pt{animation:lv-show var(--fast) var(--slow) backwards}
.lead-g.up .pt{fill:var(--ok)}.lead-g.down .pt{fill:var(--bad)}
.lead-x{display:flex;justify-content:space-between;margin:8px 0 0;font-size:var(--t-sm);color:var(--muted)}
@keyframes draw{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}
@keyframes lv-show{from{opacity:0}}
.hero.num h1{margin:0 0 24px;font-size:var(--t-lg);font-weight:600}
/* every other market is a row: name, value and change */
.watch{display:block;width:100%;padding:var(--pad) var(--pad) 8px;text-align:left;cursor:pointer;transition:transform var(--fast)}
.watch:active{transform:scale(.98)}
.watch .lead{padding:0 0 16px}
.wl{display:flex;align-items:center;gap:16px;min-height:64px}
.wl-n{flex:1;min-width:0;display:flex;flex-direction:column}
.wl-n b,.wl-n span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.wl-n b{font-weight:600}
.wl-n span{font-size:var(--t-sm);color:var(--muted)}
.wl-v{flex:none;min-width:88px;display:flex;flex-direction:column;align-items:flex-end;font-variant-numeric:tabular-nums}
.wl-v b{font-weight:600}
.wl.more{min-height:56px;font-size:var(--t-sm);font-weight:600;justify-content:space-between}
.tabs{margin-bottom:16px}
.panel{padding:8px var(--pad)}
.panel.show{animation:lv-side var(--mid) var(--ease)}
/* stories, deals and events */
.story h3{margin:0;font-size:inherit}
.st-h{display:flex;align-items:center;gap:16px;width:100%;padding:16px 0;border:0;background:none;text-align:left;cursor:pointer;transition:opacity .1s}
.st-h:active{opacity:.7}
.st-h>span{flex:1;min-width:0;display:flex;flex-direction:column;gap:4px}
.st-t{font-weight:600;line-height:1.5;text-wrap:pretty}
.story:first-of-type{margin-top:-8px}
.st-h .go{transform:rotate(90deg);transition:transform var(--mid) var(--ease)}
.st-h[aria-expanded="true"] .go{transform:rotate(-90deg)}
.st-b .lbl:first-child{margin-top:0}
.st-b>:last-child{margin-bottom:24px}
.say{margin-top:24px;padding:16px;border-radius:var(--r);background:var(--card)}
.say .lbl{margin:0 0 4px}
.parties{margin:0;font-size:20px;font-weight:600;line-height:1.3}
.lbl{margin:16px 0 4px}
.story p,.deal p,.rd-box p,.wrow p,.gterm p{margin:0;color:var(--ink)}
.dval{display:block;margin:0 0 8px;color:var(--muted)}
.lv-text{margin-top:8px}
.ev{display:flex;gap:16px;padding:0 0 24px}
.ev:last-child{padding-bottom:0}
.ev .t{flex:0 0 80px;font-size:14px;line-height:24px;font-weight:600;color:var(--muted);font-variant-numeric:tabular-nums}
.ev .e{font-weight:600}.ev .w{font-size:14px;color:var(--muted)}
.ae{display:flex;flex-wrap:wrap;align-items:baseline;gap:8px}
.ae .act{font-size:20px;font-weight:600}
.ae .exp{font-size:14px;color:var(--muted)}
.ev.past .t,.ev.past .e{color:var(--muted);font-weight:400}.ev.past .t::after{content:"Done";display:block}
.empty{color:var(--muted)}
.canada ul,.rd-bull ul,.rd-bear ul{margin:0;padding:0;list-style:none}
.canada li,.rd-bull li,.rd-bear li{position:relative;padding-left:16px;color:var(--ink)}
.canada li+li{margin-top:16px}.rd-bull li+li,.rd-bear li+li{margin-top:8px}
.canada li::before,.rd-bull li::before,.rd-bear li::before{content:"";position:absolute;left:0;top:10px;width:4px;height:4px;border-radius:50%;background:var(--muted)}
.wrow .wr,.rd-h{margin:0 0 8px}
.rd-head{margin:0 0 24px}
.rd-head h3{font-family:var(--font-display);font-weight:var(--w-display);font-size:var(--t-title);line-height:1.15;margin:0 0 8px}.rd-head p{margin:0;color:var(--ink)}
.rd-note{font-size:var(--t-sm);color:var(--muted);margin:16px 0 0}
.gterm h3{margin:0 0 4px;font-size:20px;font-weight:600}
/* interview line: the sentence itself, big enough to rehearse */
.quote{display:flex;align-items:flex-end;gap:24px;width:100%;padding:var(--pad);text-align:left;cursor:pointer;transition:transform var(--fast)}
.quote:active{transform:scale(.98)}
.quote>span{flex:1;min-width:0}
.quote .lprev{margin:0;max-width:48ch;font-family:var(--font-display);font-weight:var(--w-display);font-size:var(--t-xl);line-height:1.3;text-wrap:pretty}
.quote .qm{display:block;margin:16px 0 0;font-size:var(--t-sm);color:var(--muted)}
/* everything else in the brief, one row each */
.mrow{display:flex;align-items:center;gap:16px;width:100%;padding:16px 0;border:0;background:none;text-align:left;cursor:pointer;transition:opacity var(--fast)}
.mrow:active{opacity:.7}
.mrow:first-child{padding-top:0}
.mr-b{flex:1;min-width:0}
.mr-b b{font-weight:600}
.mrow .sum-t{margin:4px 0 0;font-size:var(--t-sm);color:var(--muted);display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.mrow .when{display:block;margin:4px 0 0;font-size:var(--t-sm);color:var(--muted);font-variant-numeric:tabular-nums}
.mrow .when+.sum-t{margin-top:0}
.lsegs{margin:-8px -24px 24px;padding:0 24px}
.line blockquote{margin:0 0 24px;font-size:20px;line-height:1.4}
.line .acts{display:flex;gap:8px}
.line .btn{flex:1;min-height:48px;padding:0 16px;font-size:14px}
/* daily check: three questions on today's brief */
.chk p{margin:0;color:var(--ink)}
.chk .btn{margin-top:24px}
.chk .chk-q{margin:0 0 24px;font-size:20px;font-weight:600;line-height:1.35;text-wrap:pretty;outline:none}
.opt{display:flex;align-items:center;gap:16px;width:100%;min-height:56px;padding:12px 16px;border:1px solid transparent;border-radius:var(--r-in);background:var(--card2);text-align:left;cursor:pointer;transition:transform var(--fast),opacity var(--fast)}
.opt+.opt{margin-top:8px}
.opt:not(:disabled):active{transform:scale(.98)}
.opt:disabled{cursor:default;color:var(--muted)}
.opt span{flex:1;min-width:0;overflow-wrap:anywhere}
.opt svg{flex:none;width:20px;height:20px}
.opt.right,.opt.wrong{color:var(--ink)}
.opt.right{font-weight:600}.opt.right svg{color:var(--ok)}
.opt.wrong svg{color:var(--bad)}
.chk-e{margin-top:24px}
.chk-e b{display:block;margin:0 0 4px;font-weight:600}
.chk-step{animation:lv-side var(--mid) var(--ease)}
.chk h3{margin:16px 0 4px;font-size:20px;font-weight:600}
/* full-screen section sheets: each one grows out of the tile that opened it (LevUI.morph) */
.sheet{position:fixed;inset:0;z-index:50;background:var(--bg);display:flex;flex-direction:column}
.sheet-bar{display:flex;align-items:center;gap:8px;width:100%;max-width:640px;margin:0 auto;padding:calc(8px + env(safe-area-inset-top)) 16px 8px 8px}
.sheet-bar h2{margin:0;font-size:20px;font-weight:600}
.sheet-x{width:44px;height:44px;border-radius:50%;border:0;background:none;color:var(--ink);display:flex;align-items:center;justify-content:center;cursor:pointer}
.sheet-x:active{background:var(--card2)}
.sheet-body{flex:1;overflow-y:auto;-webkit-overflow-scrolling:touch;padding:8px 16px calc(48px + env(safe-area-inset-bottom));max-width:640px;width:100%;margin:0 auto}
.sheet-body .sec{margin:0}
.sheet-body .sech h2{display:none}
.longread{padding:8px 0}
.longread h3{font-family:var(--font-display);font-weight:var(--w-display);font-size:var(--t-title);line-height:1.15;margin:0 0 24px;text-wrap:balance}
.lr-body p{line-height:1.65;color:var(--ink);margin:0 0 16px}
.lr-body p:first-child{font-size:20px;line-height:1.5;color:var(--ink)}
/* where the brief's facts came from */
.srcs{margin:-8px 0 0;padding:0;list-style:none}
.srcs a{display:flex;flex-direction:column;justify-content:center;gap:4px;min-height:48px;padding:8px 0;text-decoration:none;transition:opacity var(--fast)}
.src-t{text-decoration:underline;text-decoration-color:var(--muted);text-underline-offset:3px;text-wrap:pretty;overflow-wrap:anywhere}
.src-p{font-size:var(--t-sm);color:var(--muted);overflow-wrap:anywhere}
.st-acts{display:flex;gap:24px}
@media (min-width:1000px){.full>.srcs{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:64px;align-items:start}}
body.locked{overflow:hidden}

/* archive */
.archive .lv-title{margin:32px 0 0}
.archive .lv-title+p{margin:8px 0 0;color:var(--muted)}
.month{margin:var(--gap) 0 0}
.month h2{margin:0 0 8px;font-size:var(--t-lg);font-weight:600}
.arow{display:flex;align-items:baseline;gap:16px;padding:12px 0;min-height:48px;border-radius:var(--r-in);text-decoration:none;transition:opacity var(--fast)}
.arow>span:first-child{flex:1;min-width:0;display:flex;flex-direction:column}
.arow .d{font-size:var(--t-sm);color:var(--muted)}
.arow .h{margin:0 0 4px;font-weight:600;line-height:1.35;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.arow .chg{min-width:72px;text-align:right}
.arow:focus-visible{outline-offset:6px}
/* days with no written brief, only numbers, step back */
.arow.bare .d{font-size:var(--t-md)}.arow.bare .chg{font-weight:400}
/* on a computer the month sits beside its days */
@media (min-width:1000px){
  .month{display:grid;grid-template-columns:minmax(0,1fr) 640px;column-gap:64px;align-items:start}
  .month h2{position:sticky;top:32px;padding:10px 0}
}
/* days saved as plain text before the app existed */
.md{overflow-wrap:anywhere}
.md h2{font-size:20px;font-weight:600;line-height:1.35;color:var(--ink);margin:32px 0 8px}
.md>:first-child{margin-top:0}.md>:last-child{margin-bottom:0}
.md p{margin:0 0 16px}.md ul,.md ol{margin:0 0 16px;padding-left:24px}.md li{margin:0 0 8px}
.md b{font-weight:600;color:var(--ink)}
.md hr{border:0;margin:32px 0}
"""

TAB_ICONS = {
    "today": '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 17l6-6 4 4 8-8"/><path d="M14 7h7v7"/></svg>',
    "learn": '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 9l10-5 10 5-10 5z"/><path d="M6 11v5c3 2.5 9 2.5 12 0v-5"/></svg>',
    "network": '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="9" cy="8" r="3.2"/><path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6"/><circle cx="17.5" cy="9" r="2.5"/><path d="M16 14.2c2.9.3 5 2.6 5 5.8"/></svg>',
    "archive": '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="4" rx="1"/><path d="M5 8v11a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V8"/><path d="M10 12h4"/></svg>',
}

SITE_JS = r"""
(function(){
  var UI=window.LevUI;
  // stories open in place
  document.querySelectorAll('.st-h').forEach(function(b){ b.addEventListener('click', function(){ var on=b.getAttribute('aria-expanded')!=='true';
    b.setAttribute('aria-expanded', on?'true':'false'); document.getElementById(b.getAttribute('aria-controls')).classList.toggle('open', on); }); });
  // market tabs: the pill slides, and the numbers come in from that side
  document.querySelectorAll('.tabs').forEach(function(row){ var tabs=[].slice.call(row.querySelectorAll('.tab')), put=UI.pill(row,'[aria-selected="true"]');
    tabs.forEach(function(t,i){ t.addEventListener('click', function(){
      var was=tabs.findIndex(function(o){ return o.getAttribute('aria-selected')==='true'; }); if(was===i) return;
      tabs.forEach(function(o){ o.setAttribute('aria-selected','false'); var p=document.getElementById(o.getAttribute('aria-controls')); p.hidden=true; p.classList.remove('show'); });
      t.setAttribute('aria-selected','true'); var p=document.getElementById(t.getAttribute('aria-controls')); p.style.setProperty('--from',i<was?'-24px':'24px'); p.hidden=false; p.classList.add('show'); put();
    }); }); });
  // sections: a tile grows into its full story, and shrinks back when closed (back button, arrow or Escape)
  var cur=null, from={}, depth=0;
  function byId(id){ var x=id&&document.getElementById(id); return x&&x.classList.contains('sheet')?x:null; }
  function show(sh, opener){ if(!sh||sh===cur) return; var prev=cur; cur=sh; if(opener) from[sh.id]=opener;
    sh.hidden=false; sh.style.zIndex=52; if(prev) prev.style.zIndex=51; document.body.classList.add('locked'); sh.querySelector('.sheet-body').scrollTop=0;
    UI.morph(sh, from[sh.id], true, function(){ if(prev&&prev!==cur) prev.hidden=true; }); sh.querySelector('.sheet-x').focus({preventScroll:true}); }
  function back(sh){ var prev=cur; if(prev===sh) return; cur=sh;
    if(sh){ sh.hidden=false; sh.style.zIndex=51; } else document.body.classList.remove('locked');
    if(!prev) return; var o=from[prev.id]; prev.style.zIndex=52; UI.morph(prev, o, false, function(){ if(prev!==cur) prev.hidden=true; }); if(o&&o.isConnected) o.focus({preventScroll:true}); }
  document.querySelectorAll('[data-open]').forEach(function(b){ b.addEventListener('click', function(){ var id=b.getAttribute('data-open'); history.pushState({sheet:id,n:++depth},'','#'+id); show(byId(id), b); }); });
  function close(){ if(depth>0) history.back(); else { history.replaceState(null,'',location.pathname); back(null); } }
  document.querySelectorAll('.sheet-x').forEach(function(b){ b.addEventListener('click', close); });
  window.addEventListener('popstate', function(){ var n=(history.state&&history.state.n)||0, sh=byId(location.hash.slice(1)); if(n>depth) show(sh); else back(sh); depth=n; });
  document.addEventListener('keydown', function(ev){ if(ev.key==='Escape' && cur) close(); });
  depth=(history.state&&history.state.n)||0;
  // dates in words: Today, Yesterday
  document.querySelectorAll('[data-day]').forEach(function(x){ x.textContent=UI.day(x.getAttribute('data-day'), x.hasAttribute('data-noyear')); });
  // the header only needs the date when the brief isn't today's
  var top=document.querySelector('.barr .pill'); if(top&&top.textContent==='Today') top.hidden=true;
  // Learn nudge: today's lesson and the streak, from this device's Learn progress
  function drawNudge(){ var n=document.getElementById('nudge'); if(!n) return;
    try{ var st=JSON.parse(localStorage.getItem('leveraged-learn-v1')||'{}'); if(!st.track) return;
      var d=new Date(), t=d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0');
      var gap=st.last?Math.round((new Date(t+'T12:00:00')-new Date(st.last+'T12:00:00'))/864e5):99;
      var streak=(st.streak&&gap<=1+(st.freezes||0))?st.streak:0;
      var title, ok=st.last===t;
      if(st.lessonDay===t) title='Today\u2019s lesson is done';
      else if(ok) title='Your streak is safe today';   // a Daily check, or a lesson on another phone
      else if(streak) title='Due today: one lesson to keep your streak';
      else title='Start a streak today';
      n.hidden=false; n.classList.toggle('ok',ok);
      n.innerHTML='<span class="nf" aria-hidden="true">'+(ok?'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>':'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3c.5 3.5 6 5.5 6 11a6 6 0 0 1-12 0c0-2.2 1-3.8 2.2-5 .3 1.7 1.1 2.6 2.2 2.8C10 8.5 10.5 5.5 12 3z"/></svg>')+'</span><span class="nt"></span><span class="ng"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 6l6 6-6 6"/></svg></span>';
      n.querySelector('.nt').textContent=title;
    }catch(e){} }
  drawNudge();
  // interview line: one per track, defaults to the track picked in Learn
  var puts=[].map.call(document.querySelectorAll('.lsegs'),function(b){ return UI.pill(b,'[aria-pressed="true"]'); });
  var segs=document.querySelectorAll('.lseg'), qs=document.querySelectorAll('.lq');
  function showLine(k){ var found=false; qs.forEach(function(q){ if(q.getAttribute('data-k')===k) found=true; });
    if(!found) return; qs.forEach(function(q){ q.hidden=q.getAttribute('data-k')!==k; });
    document.querySelectorAll('.lprev').forEach(function(q){ q.hidden=q.getAttribute('data-k')!==k; });
    segs.forEach(function(b){ b.setAttribute('aria-pressed', b.getAttribute('data-k')===k ? 'true' : 'false'); }); puts.forEach(function(p){ p(); }); }
  segs.forEach(function(b){ b.addEventListener('click', function(){ showLine(b.getAttribute('data-k')); }); });
  try { var st=JSON.parse(localStorage.getItem('leveraged-learn-v1')||'{}'); if(st.track) showLine({pe:'ib',st:'markets'}[st.track]||st.track); } catch(e) {}
  // copy interview line (one button per level version)
  document.querySelectorAll('.copyline').forEach(function(cp){ cp.addEventListener('click', function(){
    var box=cp.closest('.line'); var vis=box?box.querySelector('.lq:not([hidden])'):null; var t=vis?vis.innerText:'';
    (navigator.clipboard?navigator.clipboard.writeText(t):Promise.reject()).then(function(){cp.textContent='Copied';setTimeout(function(){cp.textContent='Copy'},1600)}).catch(function(){ UI.toast("Couldn't copy. Press and hold the text instead."); }); }); });
  // Coming up: events whose time has passed (Toronto time) are marked Done
  (function(){
    function torNow(){ var p={}; try{ new Intl.DateTimeFormat('en-CA',{timeZone:'America/Toronto',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).formatToParts(new Date()).forEach(function(x){p[x.type]=x.value;}); }catch(e){ return null; }
      return {iso:p.year+'-'+p.month+'-'+p.day, min:(+p.hour)*60+(+p.minute)}; }
    function run(){
      var now=torNow(); if(!now) return;
      document.querySelectorAll('.cal-list').forEach(function(list){
        var iso=list.getAttribute('data-iso'); var evs=[].slice.call(list.querySelectorAll('.ev'));
        var past=function(ev){ var m=ev.getAttribute('data-min'); if(m===''||m===null) return false; return iso<now.iso || (iso===now.iso && +m<=now.min); };
        evs.forEach(function(ev){ ev.classList.toggle('past', past(ev)); });
        var v=list.closest('.lvlv')||document; var tile=v.querySelector('[data-cal]'); if(!tile) return;
        var left=evs.filter(function(ev){ return !past(ev); });
        var w=tile.querySelector('.cal-w'), t=tile.querySelector('.cal-e');
        if(!w||!t||!evs.length) return;
        if(left.length){ w.textContent=left[0].querySelector('.t').textContent; t.textContent=left[0].querySelector('.e').textContent; }
        else { w.textContent='All done'; t.textContent="Results land in tomorrow's brief."; }
      });
    }
    run(); setInterval(run, 60000);
  })();
  // level versions: Intern / Analyst / Partner (shared with Learn)
  var KEY='leveraged-learn-v1';
  function getState(){ try{ return JSON.parse(localStorage.getItem(KEY)||'{}'); }catch(e){ return {}; } }
  function setLevel(l, save){
    var vs=document.querySelectorAll('.lvlv'); if(!vs.length) return;
    var ok=false; vs.forEach(function(v){ if(v.getAttribute('data-level')===l) ok=true; }); if(!ok) l='analyst';
    vs.forEach(function(v){ v.hidden=v.getAttribute('data-level')!==l; });
    document.querySelectorAll('.lvlbtn').forEach(function(b){ b.setAttribute('aria-pressed', b.getAttribute('data-lvl')===l?'true':'false'); });
    if(save){ try{ var st=getState(); st.level=l; localStorage.setItem(KEY, JSON.stringify(st)); }catch(e){} }
  }
  document.querySelectorAll('.lvlbtn').forEach(function(b){ b.addEventListener('click', function(){ setLevel(b.getAttribute('data-lvl'), true); }); });
  setLevel(getState().level || 'analyst', false);
  // today's numbers count up once: the lead from the last close, the changes from zero
  document.querySelectorAll('.hero.num [data-n],.watch [data-n]').forEach(function(c){ if(c.closest('.lvlv[hidden]')) return;
    UI.roll(c, +c.getAttribute('data-n'), {from:+c.getAttribute('data-from')||0, pre:c.getAttribute('data-pre')||'', suf:c.getAttribute('data-suf')||'', dp:+c.getAttribute('data-dp')}); });

  // Daily check: three questions on the brief. On Today it gives XP once per brief; older briefs are practice, with no XP
  var SB_URL="https://dhgkaxebqwqoqdjmrkqi.supabase.co", SB_KEY="sb_publishable_vXGHGR5nhC8sl6qeEr0rKw_339O-zOh";
  function make(tag, cls, text){ var n=document.createElement(tag); if(cls) n.className=cls; if(text!=null) n.textContent=text; return n; }
  function button(cls, text, fn){ var b=make('button', cls, text); b.type='button'; b.addEventListener('click', fn); return b; }
  function icon(d){ var t=document.createElement('template'); t.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+d+'"/></svg>'; return t.content.firstChild; }
  function saveState(st){ try{ localStorage.setItem(KEY, JSON.stringify(st)); }catch(e){} }
  // The account: loaded only for signed-in people, after the last question. The XP is already saved on this device
  function account(){
    var signedIn=false; try{ signedIn=!!localStorage.getItem('sb-'+SB_URL.split('/')[2].split('.')[0]+'-auth-token'); }catch(e){}
    if(!signedIn) return Promise.resolve(null);
    return new Promise(function(ok){ if(window.supabase) return ok(); var s=make('script'); s.src='vendor/supabase-js-2.121.0.js'; s.onload=s.onerror=function(){ ok(); }; document.head.append(s); }).then(function(){
      if(!window.supabase) return {error:true};
      var sb=window.supabase.createClient(SB_URL, SB_KEY, {auth:{persistSession:true,autoRefreshToken:true,detectSessionInUrl:false}});
      return sb.auth.getSession().then(function(r){ var u=r.data&&r.data.session&&r.data.session.user; if(!u) return null;
        return sb.from('profiles').select('id').eq('id', u.id).maybeSingle().then(function(p){ return p.error?{error:true}:p.data?{sb:sb}:null; }); });
    }).catch(function(){ return {error:true}; });
  }
  function pay(day, right, xp){
    return account().then(function(a){ if(!a) return; if(a.error) return {error:true};
      return a.sb.rpc('finish_daily_check', {p_day:day, p_right:right}).then(function(r){
        if(!r.error) return r.data;
        if(r.error.code==='LV001') return {closed:true};   // the database only pays for a recent brief
        if(r.error.code!=='PGRST202') return {error:true};   // sql/03 hasn't been run yet: use the function Learn uses
        return a.sb.rpc('award_xp', {p_amount:xp, p_source:'daily-check'}).then(function(q){ return q.error?{error:true}:{profile:q.data}; }); });
    }).catch(function(){ return {error:true}; }).then(function(r){ if(!r) return;
      var st=getState();
      if(r.already||r.closed){ st.xp=Math.max(0,(st.xp||0)-xp); if(st.daily) st.daily.xp=Math.max(0,st.daily.xp-xp); if(r.closed&&st.check) st.check.xp=0; }
      else if(r.error) st.owedXP=(st.owedXP||0)+xp;   // goes to the account with the next lesson
      else if(r.profile) UI.applyProfile(st, r.profile);
      saveState(st); drawNudge(); return r; });
  }
  var checks=[];
  document.querySelectorAll('.dcheck').forEach(function(sec){
    var qs; try{ qs=JSON.parse(sec.querySelector('script').textContent); }catch(e){ return; }
    var iso=sec.getAttribute("data-brief"), box=sec.querySelector('.chk'), side=sec.querySelector('.sech span'), i=0, right=0;
    // the database counts days in Toronto time, and stops paying after 4
    var practice=sec.hasAttribute('data-practice') || (Date.parse(new Date().toLocaleDateString('en-CA',{timeZone:'America/Toronto'}))-Date.parse(iso))/864e5>4;
    function put(){ var d=make('div','chk-step'); [].forEach.call(arguments, function(x){ if(x) d.append(x); }); box.replaceChildren(d); return d; }
    function intro(){ side.textContent=''; put(make('p','',practice?'3 practice questions from this brief. They don\u2019t earn XP.':'3 questions on today\u2019s brief. Up to 20\u00a0XP.'), button('btn','Start',function(){ i=right=0; ask(); })); }
    function finished(c){ side.textContent=''; put(make('p','',c.right+' of 3 right and '+c.xp+' XP earned. The next check comes with the next brief.')); }
    function ask(){
      var q=qs[i], h=make('h3','chk-q',q.q), list=make('div'), out=make('div','chk-e');
      h.tabIndex=-1; out.setAttribute('role','status');
      side.textContent='Question '+(i+1)+' of 3';
      q.options.forEach(function(o,k){ list.append(button('opt','',function(){
        var good=k===q.answer; if(good) right++;
        [].forEach.call(list.children, function(b,n){ b.disabled=true;
          if(n===q.answer){ b.classList.add('right'); b.append(icon('M5 12.5l4.5 4.5L19 7.5')); }
          else if(n===k){ b.classList.add('wrong'); b.append(icon('M6 6l12 12M18 6L6 18')); } });
        out.append(make('b', '', good?'Right':'Not quite'), make('p','',q.exp));
        var next=button('btn', i<2?'Next':'See result', function(){ if(++i<3) ask(); else finish(); }); step.append(next); next.focus({preventScroll:true});
        next.scrollIntoView({block:'nearest', behavior:UI.still?'auto':'smooth'});
      })); list.lastChild.append(make('span','',o)); });
      var step=put(h, list, out); h.focus({preventScroll:true});
      var top=sec.getBoundingClientRect().top; if(top<0||top>innerHeight*.6) sec.scrollIntoView({block:'start', behavior:UI.still?'auto':'smooth'});
    }
    function finish(){
      if(practice){ side.textContent=''; var p=put(make('h3','',right===3?'All 3 right':right+' of 3 right'), make('p','','This was practice, so no XP.'), button('btn ghost','Try again',function(){ i=right=0; ask(); })); p.tabIndex=-1; p.style.outline='none'; p.focus({preventScroll:true}); return; }
      var st=getState(), xp=5+5*right; if(st.check&&st.check.day>=iso) return finished(st.check);   // finished in another tab
      UI.addXP(st, xp); var s=UI.bumpStreak(st); st.check={day:iso, right:right, xp:xp}; saveState(st); drawNudge();
      var n=make('div','hero-n'), days=UI.liveStreak(st), note=make('p','',s.newDay?(days===1?'Your streak starts today.':'Your streak is now '+days+' days.'):'Your streak is safe today.'), go=make('a','btn ghost','Next lesson'); go.href='learn.html';
      side.textContent=''; put(n, make('div','hero-l','XP earned'), make('h3','',right===3?'All 3 right':right+' of 3 right'), note, go).tabIndex=-1;
      UI.roll(n, xp, {pre:'+'}); box.firstChild.style.outline='none'; box.firstChild.focus({preventScroll:true});
      pay(iso, right, xp).then(function(r){ if(!r) return; if(r.already) note.textContent='You already did this check on another device, so its XP is counted once.';
        else if(r.closed){ n.textContent='0'; note.textContent='This check has closed, so it counted as practice with no XP.'; }
        else if(r.error) note.textContent='Saved on this device. The XP joins your account with your next lesson.';
        else { var d=UI.liveStreak(getState()); if(s.newDay&&d>1) note.textContent='Your streak is now '+d+' days.'; } });
    }
    function draw(){ var c=getState().check; if(!practice&&c&&c.day>=iso) finished(c); else intro(); }
    draw(); sec.hidden=false; checks.push(draw);
  });
  window.addEventListener('pageshow', function(e){ if(e.persisted){ drawNudge(); checks.forEach(function(f){ f(); }); } });
  if(location.hash){ var t=document.getElementById(location.hash.slice(1)); if(t && t.closest('.lvlv')) setLevel(t.closest('.lvlv').getAttribute('data-level'), false); show(byId(location.hash.slice(1))); }
})();
"""


PAGE_DESC = "The daily market brief for finance students: what moved, why it matters and one line for interviews."


def page(title, body, root, active, wide=False, desc=PAGE_DESC):
    def tab(href, label, key):
        cls = ' class="on" aria-current="page"' if key == active else ""
        return f'<a href="{root}{href}"{cls}>{TAB_ICONS[key]}{label}</a>'
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#0B0E14">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black">
<title>{html.escape(title)}</title>
<meta name="description" content="{desc}">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{desc}">
<meta property="og:image" content="https://leveraged-app.github.io/morning-brief/assets/social.png">
<meta property="og:type" content="website">
<meta name="twitter:card" content="summary_large_image">
<link rel="preconnect" href="https://cdn.fontshare.com" crossorigin>
<link rel="preload" href="{root}assets/fonts/geist.woff2" as="font" type="font/woff2" crossorigin>
<link rel="icon" href="{root}assets/favicon.png">
<link rel="apple-touch-icon" href="{root}assets/apple-touch-icon.png">
<script src="{root}assets/theme.js?v={ASSETS_VERSION}"></script>
<link rel="stylesheet" href="{root}assets/theme.css?v={ASSETS_VERSION}">
<script src="{root}assets/ui.js?v={ASSETS_VERSION}"></script>
<script src="{root}assets/gate.js?v={ASSETS_VERSION}"></script>
<style>{SITE_CSS}</style></head>
<body><div class="wrap{' wide' if wide else ''}">
<div class="appbar"><div class="brand"><span class="mark" aria-hidden="true"></span>{SITE_NAME}</div>
<div class="barr">{{datepill}}<a class="gear" href="{root}settings.html" aria-label="Settings"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/></svg></a></div></div>
{'<a id="nudge" class="nudge" href="learn.html" hidden></a>' if active == 'today' else ''}{body}
<footer>Written with AI, so it can contain errors. For education only, not investment advice.<br>Market data: Financial Modeling Prep, FRED (Federal Reserve Bank of St. Louis) and the Bank of Canada. Some numbers come from ETFs that track an index and may be delayed.<span class="flinks"><a href="{root}terms.html">Terms</a><a href="{root}privacy.html">Privacy</a><a href="mailto:leveragedbrief@gmail.com">Contact</a></span></footer>
</div>
<nav class="tabbar" aria-label="Main"><div class="in">{tab("index.html", "Today", "today")}{tab("learn.html", "Learn", "learn")}{tab("network.html", "Network", "network")}{tab("archive.html", "Archive", "archive")}</div></nav>
<script>{SITE_JS}</script>
</body></html>"""


def _chg(d):
    if d is None:
        return "n/a", '<span class="chg na">n/a</span>'
    chg = fmt_change(d["value"], d["prev"], d["kind"])
    cls = "up" if chg.startswith("▲") else "down"
    if not re.search(r"[1-9]", chg):  # no change: no arrow and no colour
        cls, chg = "na", chg[1:].strip()
    m = re.fullmatch(r"([▲▼] )([\d.]+)(%| bps)", chg)  # lets the page count the number up
    roll = (f' data-pre="{m.group(1)}" data-n="{m.group(2)}" data-suf="{m.group(3)}" '
            f'data-dp="{len(m.group(2).partition(".")[2])}"') if m else ""
    return fmt_value(d["value"], d["kind"]), f'<span class="chg {cls}"{roll}>{chg}</span>'


def lead_chart(points, days, side):
    """The lead market over the last few briefs, spaced by date: one line, and a dot where it is now."""
    if len(points) < 3 or len(points) != len(days) or max(points) == min(points):
        return ""
    lo, hi = min(points), max(points)
    at = [dt.date.fromisoformat(d).toordinal() for d in days]
    span = (at[-1] - at[0]) or 1
    xy = [(round(2 + (a - at[0]) / span * 330, 1), round(112 - (v - lo) / (hi - lo) * 104, 1)) for a, v in zip(at, points)]
    path = "M" + "L".join(f"{x} {y}" for x, y in xy)
    return (f'<svg class="lead-g {side}" viewBox="0 0 340 120" aria-hidden="true"><path class="ln" pathLength="1" d="{path}"/>'
            f'<circle class="pt" cx="{xy[-1][0]}" cy="{xy[-1][1]}" r="5"/></svg>'
            f'<span class="lead-x"><span data-day="{days[0]}">{short_date(days[0])}</span>'
            f'<span data-day="{days[-1]}">{short_date(days[-1])}</span></span>')


def lead_html(name, d, hist, days):
    """The first market, shown big. Uses spans only, so it can sit inside a button."""
    val, chip = _chg(d)
    side = "up" if 'class="chg up' in chip else "down" if 'class="chg down' in chip else ""
    chart = lead_chart((hist or {}).get(name, []), (days or {}).get(name, []), side)
    roll = f' data-n="{round(d["value"], 2)}" data-from="{round(d["prev"], 2)}" data-dp="2"' if d["kind"] == "index" else ""
    return (f'<span class="lead"><span class="lead-n">{html.escape(d.get("label", name))}</span><span class="lead-v"{roll}>{val}</span>'
            f'<span class="lead-c">{chip}<span>{"Last close" if d.get("live") else "Close before"} '
            f'{fmt_value(d["prev"], d["kind"])}</span></span>{chart}</span>')


def market_row(label, sub, d):
    val, chip = _chg(d)
    return (f'<span class="wl"><span class="wl-n"><b>{html.escape(label)}</b>{f"<span>{html.escape(sub)}</span>" if sub else ""}</span>'
            f'<span class="wl-v"><b>{val}</b>{chip}</span></span>')


def add_history(records, keep=12):
    """Give each day the readings from its last few briefs, oldest first. records: newest first."""
    for i, r in enumerate(records):
        r["hist"], r["hist_days"] = {}, {}
        for name, d in r["nums"].items():
            if not d:
                continue
            seen, days = [d["value"]], [r["iso"]]
            for old in records[i + 1:]:
                o = old["nums"].get(name)
                # Skip sample days, and days that used another source (an ETF price isn't on the index's scale)
                if o and len(seen) < keep and old.get("demo") == r.get("demo") and o.get("label", name) == d.get("label", name):
                    seen.append(o["value"])
                    days.append(old["iso"])
            r["hist"][name], r["hist_days"][name] = seen[::-1], days[::-1]


def as_of_label(nums):
    """Says so when every number is yesterday's close. During the day the "Last close" line already explains the change."""
    return "" if any(d and d.get("live") for d in nums.values()) else "<span>At the last close</span>"


def markets_html(nums, skip=""):
    """Every market in tabs. skip: the one already shown big above."""
    if not any(nums.values()):
        return ""
    tabs, panels = [], []
    live = any(d and d.get("live") for d in nums.values())
    for i, (label, names) in enumerate([t for t in MARKET_TABS if any(nums.get(n) and n != skip for n in t[1])]):
        pid = f"mk{i}"
        tabs.append(f'<button class="tab" type="button" role="tab" id="t{pid}" aria-controls="{pid}" '
                    f'aria-selected="{"true" if i == 0 else "false"}">{label}</button>')
        rows = []
        for name in [n for n in names if nums.get(n) and n != skip]:  # numbers we couldn't get are left out
            d = nums[name]
            title, _, unit = d.get("label", name).partition(" (")  # "Gold ($/oz)" becomes Gold, with $/oz underneath
            sub = ", ".join(x for x in (unit.rstrip(")"), "at the close" if live and not d.get("live") else "") if x)
            rows.append(market_row(title, sub[:1].upper() + sub[1:], d))
        panels.append(f'<div class="panel lv-card{" show" if i == 0 else ""}" id="{pid}" role="tabpanel" '
                      f'aria-labelledby="t{pid}"{"" if i == 0 else " hidden"}>{"".join(rows)}</div>')
    return (f'<section class="sec" aria-label="Markets"><div class="sech"><h2>Markets</h2>{as_of_label(nums)}</div>'
            f'<div class="tabs tabrow" role="tablist" aria-label="Market groups">{"".join(tabs)}</div>{"".join(panels)}</section>')


def _first_sentence(t, n=140):
    t = (t or "").strip()
    m = re.match(r"(.+?[.!?])(\s|$)", t)
    t = m.group(1) if m else t
    return t if len(t) <= n else t[:n - 1].rstrip() + "…"


ARROW = '<svg class="go" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 6l6 6-6 6"/></svg>'


def sheet(sid, title, inner):
    return (f'<section class="sheet" id="{sid}" role="dialog" aria-modal="true" aria-labelledby="{sid}-t" hidden>'
            f'<div class="sheet-bar"><button class="sheet-x" type="button" aria-label="Close">'
            f'<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 6l-6 6 6 6"/></svg></button>'
            f'<h2 id="{sid}-t">{title}</h2></div><div class="sheet-body">{inner}</div></section>')


def sources_html(sources, iso):
    """Linked titles with the publisher and date under each. Every link opens in a new tab."""
    e, items = html.escape, ""
    for x in sources:
        about = [x["publisher"]] if x.get("publisher") else []
        if x.get("date"):
            d = dt.date.fromisoformat(x["date"])
            about.append(f"{d:%b} {d.day}" + ("" if x["date"][:4] == iso[:4] else f", {d.year}"))
        line = f'<span class="src-p">{e(", ".join(about))}</span>' if about else ""
        items += (f'<li><a href="{e(x["url"])}" target="_blank" rel="noopener"><span class="src-t">{e(x.get("title") or "Source")}</span>'
                  f'{line}<span class="sr"> (opens in a new tab)</span></a></li>')
    return f'<ul class="srcs">{items}</ul>'


def full_html(title, text):
    e = html.escape
    paras = [p.strip() for p in re.split(r"\n\s*\n|\n", text or "") if p.strip()]
    body = "".join(f"<p>{e(p)}</p>" for p in paras)
    return (f'<article class="longread"><h3>{e(title)}</h3>'
            f'<div class="lr-body">{body}</div></article>')


def more_row(sid, label, body, attrs=""):
    """One row under "More from today". It opens the full section."""
    return (f'<button class="mrow" type="button" data-open="{sid}"{attrs}><span class="mr-b"><b>{label}</b>'
            f'{body}</span>{ARROW}</button>')


def state_html(title, text, href="", action=""):
    """A message for when something is missing: what happened, then one thing to do."""
    link = f'<a class="btn-s" href="{href}">{action}</a>' if href else ""
    return f'<section class="sec"><div class="lv-state"><h2>{title}</h2><p>{text}</p>{link}</div></section>'


# ---------------------------------------------------------------------------
# DAILY CHECK: three questions built from the day's own numbers and text. No AI call, so it costs nothing,
# and each right answer is either worked out from the numbers or copied from the brief.
# ---------------------------------------------------------------------------
def _ask(rng, q, right, wrong, exp):
    """One question, or None if two options would read the same."""
    options = [right] + wrong
    if len({o.strip().lower() for o in options}) != len(options) or not all(o.strip() for o in options):
        return None
    rng.shuffle(options)
    return {"q": q, "options": options, "answer": options.index(right), "exp": exp}


def _from_text(rng, d, level):
    out = []
    terms = [g for g in d.get("glossary", []) if g.get("term") and 0 < len(g.get("meaning", "")) <= 110]
    if level == "intern" and len(terms) >= 4:
        g = rng.choice(terms)
        out.append(_ask(rng, f"What does \u201c{g['term']}\u201d mean?", g["meaning"],
                        [x["meaning"] for x in rng.sample([x for x in terms if x is not g], 3)], "From Words to know in today's brief."))
    why = [(st, _first_sentence(st.get("why_happened", ""), 130)) for st in d.get("stories", []) if st.get("title")]
    why = [(st, w) for st, w in why if w and not w.endswith("…")]
    if len(why) >= 3:
        st, w = rng.choice(why)
        out.append(_ask(rng, f"What was behind this story? \u201c{st['title']}\u201d", w, [x for s2, x in why if s2 is not st][:3],
                        st.get("why_matters") or "From What moved in today's brief."))
    deals = [x for x in d.get("deals", []) if x.get("type") == "Acquisition" and x.get("buyer") and x.get("target")]
    if len(deals) >= 2:
        x = rng.choice(deals)
        others = [y[k] for y in deals if y is not x for k in ("buyer", "target")]
        out.append(_ask(rng, f"In today's deals, who is the buyer for {x['target']}?", x["buyer"], others[:3], x.get("why") or "From Deals in today's brief."))
    return [x for x in out if x]


def _bps(n):
    return f"{n:g} bp{'' if n == 1 else 's'}"


def _from_numbers(rng, nums):
    out, moves = [], []
    for name in ("S&P 500", "TSX", "Nasdaq", "WTI oil ($/bbl)", "Gold ($/oz)", "USD/CAD", "Bitcoin"):
        d = nums.get(name)
        if d and d["prev"]:
            lab = {"WTI oil ($/bbl)": "WTI oil", "Gold ($/oz)": "Gold"}.get(name, d.get("label", name))
            moves.append((round((d["value"] - d["prev"]) / d["prev"] * 100, 2), lab, d))
    for pct, lab, d in moves[:1]:
        if abs(pct) >= 0.05:
            way, other, size = ("Up", "Down", abs(pct)) if pct > 0 else ("Down", "Up", abs(pct))
            out.append(_ask(rng, f"How had the {lab} moved in today's brief?", f"{way} {size:.2f}%",
                            [f"{other} {size:.2f}%", f"{way} {size + 1.5:.2f}%", f"{other} {size + 1.5:.2f}%"],
                            f"It was at {fmt_value(d['value'], d['kind'])}, compared with {fmt_value(d['prev'], d['kind'])} at the previous close."))
    if len(moves) >= 4:
        top = sorted(moves, key=lambda m: -abs(m[0]))
        if abs(top[0][0]) - abs(top[1][0]) >= 0.1:
            out.append(_ask(rng, "Which of these had the biggest move in today's brief, up or down?", top[0][1], [m[1] for m in top[1:4]],
                            f"{top[0][1]} was {'up' if top[0][0] > 0 else 'down'} {abs(top[0][0]):.2f}%. Next was {top[1][1]}, "
                            f"{'up' if top[1][0] > 0 else 'down'} {abs(top[1][0]):.2f}%."))
    return [x for x in out if x]


def _from_ideas(rng, nums, level):
    out = []
    for name in ("US 10Y yield", "Canada 10Y yield"):
        d = nums.get(name)
        bps = round((d["value"] - d["prev"]) * 100) if d else 0
        if not bps or round(d["value"] * 100) - round(d["prev"] * 100) != bps:  # must match the two rounded levels we show
            continue
        lab, n = name.replace("10Y", "10-year"), abs(bps)
        right, wrong = ("They fell", "They rose") if bps > 0 else ("They rose", "They fell")
        out.append(_ask(rng, f"The {lab} {'rose' if bps > 0 else 'fell'} {_bps(n)}. What does that say about the prices of those bonds?",
                        right, [wrong, "They didn't change"], "Bond prices and yields move in opposite directions, because the payments on an existing bond are fixed."))
        if level != "intern":
            out.append(_ask(rng, f"The {lab} went from {d['prev']:.2f}% to {d['value']:.2f}%. How many basis points is that?",
                            _bps(n), [_bps(n / 10), _bps(n * 10), _bps(n * 100)],
                            f"One basis point is 0.01 of a percentage point, so a move of {n / 100:.2f} points is {_bps(n)}."))
        break
    d = nums.get("USD/CAD")
    if d and f"{d['value']:.4f}" != f"{d['prev']:.4f}":
        up = d["value"] > d["prev"]
        out.append(_ask(rng, f"USD/CAD went from {d['prev']:.4f} to {d['value']:.4f}. What happened to the loonie?",
                        "It weakened against the US dollar" if up else "It strengthened against the US dollar",
                        ["It strengthened against the US dollar" if up else "It weakened against the US dollar", "It didn't change against the US dollar"],
                        "USD/CAD is the price of one US dollar in Canadian dollars. " + ("A higher number means the loonie buys less." if up else "A lower number means the loonie buys more.")))
    d = nums.get("VIX")
    if d and level != "partner":
        out.append(_ask(rng, f"The VIX was at {d['value']:.2f} in today's brief. What does it measure?", "How much investors expect the S&P 500 to swing",
                        ["How many S&P 500 stocks are rising", "The interest rate on US government bonds", "How many shares were traded that day"],
                        "The VIX comes from S&P 500 option prices and looks at the next 30 days."))
    return [x for x in out if x]


def daily_check(rec, d, level="analyst"):
    """Three questions: one from the text, one from the numbers, one idea behind them. The same day always gives the same ones."""
    rng = random.Random(f"{rec.get('iso')}-{level}")
    pools = [_from_text(rng, d, level), _from_numbers(rng, rec["nums"]), _from_ideas(rng, rec["nums"], level)]
    picked = []
    while len(picked) < 3 and any(pools):
        for pool in pools:
            if pool and len(picked) < 3:
                picked.append(pool.pop(rng.randrange(len(pool))))
    return picked if len(picked) == 3 else []


def check_html(rec, d, level, practice=False):
    import json
    qs = daily_check(rec, d, level)
    if not qs:
        return ""
    data = json.dumps(qs, ensure_ascii=False).replace("<", "\\u003c")  # can't close the script tag early
    return (f'<section class="sec dcheck" data-brief="{html.escape(rec.get("iso", ""))}" {" data-practice" if practice else ""} aria-label="Daily check" hidden>'
            f'<div class="sech"><h2>Daily check</h2><span></span></div><div class="chk lv-card"></div>'
            f'<script type="application/json">{data}</script></section>')


def _day_variant(rec, root, level="analyst", edition=""):
    e = html.escape
    note = '<p class="note full">Sample numbers (demo mode), not real market data.</p>' if rec.get("demo") else ""
    d = rec.get("data") or parse_brief(rec.get("written", "")) or parse_markdown_brief(rec.get("written", ""))
    d = tidy_brief(d)
    if not d and looks_like_json(rec.get("written", "")):
        rec = dict(rec, written="_This day's written brief couldn't be formatted._")
    if not d and rec.get("written", "").startswith("_AI sections not generated"):  # days saved before Dec 31, 2026
        rec = dict(rec, written=NO_BRIEF)
    if not d:  # older days saved before the redesign
        weekday = dt.date.fromisoformat(rec["iso"]).strftime("%A")
        text = rec["written"].strip()
        plain = re.sub(r' style="[^"]*"', "", md_to_html(text))  # those styles are for the email
        nums, hist = rec["nums"], rec.get("hist")
        lead = next((n for n in ("S&P 500", "TSX", "Nasdaq") if nums.get(n)), "")
        last = rec.get("last_full")
        go = ((f"{root}days/{last}.html", "Read that brief") if last else (f"{root}archive.html", "Open archive"))
        tail = f" The last full brief is from {short_date(last)}." if last else " Earlier briefs are in the archive."
        if not any(nums.values()):
            rest = state_html("No market numbers for this day", "The data sources didn't answer when this brief was made." + tail, *go)
        elif "\n" in text:
            rest = f'<section class="sec full"><div class="card md">{plain}</div></section>'
        else:
            why = "Only the market numbers came through." if text == NO_BRIEF else e(text.strip("_"))
            rest = state_html(f"No written brief for {weekday}", why + tail, *go)
        big = lead_html(lead, nums[lead], hist, rec.get("hist_days")) if lead else ""
        check = check_html(rec, {}, "analyst", practice=bool(root))
        return (f'<div class="day"><section class="hero num{"" if big else " full"}"><h1>{weekday}\'s markets</h1>{big}</section>{note}'
                f'{markets_html(nums, lead)}{rest}{check}</div>')

    nums = rec["nums"]
    hero = (f'<section class="hero full"><h1 class="lv-title">{e(d.get("headline", ""))}</h1>'
            f'<p class="mood">{e(d.get("mood", ""))}</p>{edition}</section>')

    more_rows, sheets = [], []
    srcs = [x for x in d.get("sources") or [] if isinstance(x, dict) and link_key(x.get("url"))]

    # Markets: the first one big, a few rows, and every number in the sheet
    hist = rec.get("hist") or {}
    shown = [n for n in ("S&P 500", "TSX", "Nasdaq", "US 10Y yield", "WTI oil ($/bbl)", "USD/CAD") if nums.get(n)][:4]
    count = sum(1 for x in nums.values() if x)
    markets = ""
    if shown:
        rows = [market_row({"WTI oil ($/bbl)": "Oil", "US 10Y yield": "US 10-year"}.get(n, nums[n].get("label", n).split(" (")[0]), "", nums[n])
                for n in shown[1:]]
        markets = (f'<section class="sec" aria-label="Markets"><div class="sech"><h2>Markets</h2>{as_of_label(nums)}</div>'
                   f'<button class="watch lv-card" type="button" data-open="markets">{lead_html(shown[0], nums[shown[0]], hist, rec.get("hist_days"))}{"".join(rows)}'
                   f'<span class="wl more">All {count} markets{ARROW}</span></button></section>')
        sheets.append(sheet("markets", "Markets", markets_html(nums)))

    # What moved: each story opens in place
    stories = d.get("stories", [])
    moved = ""
    if stories:
        blocks = []
        for i, st in enumerate(stories, 1):
            more = ""
            if st.get("full"):
                fid = f"story{i}"
                more = f'<button class="lv-text" type="button" data-open="{fid}">Full story</button>'
                sheets.append(sheet(fid, "Full story", full_html(st.get("title", ""), st["full"])))
            mine = [x for x in srcs if x["url"] in (st.get("sources") or [])]
            if mine:
                more += f'<button class="lv-text" type="button" data-open="src{i}">Sources</button>'
                sheets.append(sheet(f"src{i}", "Sources", f'<div class="longread"><h3>{e(st.get("title", ""))}</h3>{sources_html(mine, rec["iso"])}</div>'))
            if more:
                more = f'<div class="st-acts">{more}</div>'
            why = (f'<div class="lbl">Why it happened</div><p>{e(st["why_happened"])}</p>' if st.get("why_happened") else "")
            if st.get("interview"):
                why += (f'<div class="lbl">Why it matters</div><p>{e(st.get("why_matters", ""))}</p>'
                        f'<div class="say"><div class="lbl">In interviews</div><p>{e(st["interview"].strip(' "“”'))}</p></div>')
            else:  # days written before the interview line existed
                why += f'<div class="say"><div class="lbl">Why it matters</div><p>{e(st.get("why_matters", ""))}</p></div>'
            blocks.append(f'<article class="story"><h3><button class="st-h" type="button" aria-expanded="false" aria-controls="st{i}">'
                          f'<span><span class="st-t">{e(st.get("title", ""))}</span></span>{ARROW}</button></h3>'
                          f'<div class="fold" id="st{i}"><div><div class="st-b">{why}{more}</div></div></div></article>')
        moved = (f'<section class="sec" aria-label="What moved"><div class="sech"><h2>What moved</h2></div>'
                 f'<div class="lv-list">{"".join(blocks)}</div></section>')

    # Deals
    deals = d.get("deals", [])
    if deals:
        x = deals[0]
        names = lambda x: " and ".join(v for v in (x.get("buyer", ""), x.get("target", "")) if v)
        more_rows.append(more_row("deals", "Deals", f'<span class="sum-t">{e(names(x))}</span>'))
        dl = []
        for j, x in enumerate(deals, 1):
            more = ""
            if x.get("full"):
                fid = f"deal{j}"
                more = f'<button class="lv-text" type="button" data-open="{fid}">Full story</button>'
                sheets.append(sheet(fid, "Full story", full_html(names(x), x["full"])))
            dl.append(f'<article class="deal"><h3 class="parties">{e(names(x))}</h3>'
                      f'<span class="dval">{e(x.get("type", "Deal"))}, {e(re.sub("^About", "about", x.get("value") or "undisclosed"))}</span><p>{e(x.get("why", ""))}</p>{more}</article>')
        sheets.insert(0, sheet("deals", "Deals", f'<div class="deals">{"".join(dl)}</div>'))

    # Out today: data that already came out, actual vs expected
    res = [r_ for r_ in d.get("results", []) if r_.get("event")]
    if res:
        r0 = res[0]
        def _ae(r_):
            a, x = r_.get("actual", ""), r_.get("expected", "")
            return (a + (f" vs {x} est." if x else "")).strip()
        more_rows.append(more_row("out", "Out today",
                              f'<span class="when">{e(_ae(r0) or r0.get("time", ""))}</span><span class="sum-t">{e(r0.get("event", ""))}</span>'))
        rows = "".join(
            f'<div class="ev"><div class="t">{e(r_.get("time", ""))}</div><div><div class="e">{e(r_.get("event", ""))}</div>'
            + (f'<div class="ae"><span class="act">{e(r_.get("actual", ""))}</span>'
               + (f'<span class="exp">vs {e(r_.get("expected", ""))} expected</span>' if r_.get("expected") else "") + '</div>'
               if r_.get("actual") else "")
            + f'<div class="w">{e(r_.get("why", ""))}</div></div></div>' for r_ in res)
        sheets.append(sheet("out", "Out today", f'<div class="timeline">{rows}</div>'))

    # Coming up (the page greys out events once their time passes)
    cal = d.get("calendar", [])
    iso = e(rec.get("iso", ""))
    def _mins(t):
        m = re.match(r"^\s*(\d{1,2})(?::(\d{2}))?\s*([AP])\.?M", t or "", re.I)
        if not m:
            return ""
        h = int(m.group(1)) % 12 + (12 if m.group(3).upper() == "P" else 0)
        return str(h * 60 + int(m.group(2) or 0))
    if cal:
        c0 = cal[0]
        body = f'<span class="when cal-w">{e(c0.get("time", ""))}</span><span class="sum-t cal-e">{e(c0.get("event", ""))}</span>'
    else:
        body = f'<span class="sum-t">{e(d.get("calendar_note") or "Nothing major on the calendar today.")}</span>'
    more_rows.append(more_row("coming", "Coming up", body, f' data-cal data-iso="{iso}"'))
    evs = "".join(f'<div class="ev" data-min="{_mins(c.get("time", ""))}"><div class="t">{e(c.get("time", ""))}</div><div><div class="e">{e(c.get("event", ""))}</div>'
                  f'<div class="w">{e(c.get("why", ""))}</div></div></div>' for c in cal) or \
        f'<div class="empty">{e(d.get("calendar_note") or "Nothing major on the calendar today.")}</div>'
    sheets.append(sheet("coming", "Coming up", f'<div class="timeline cal-list" data-iso="{iso}">{evs}</div>'))

    # Canada desk
    can = d.get("canada", [])
    if can:
        more_rows.append(more_row("canada", "Canada desk", f'<span class="sum-t">{e(_first_sentence(can[0], 110))}</span>'))
        sheets.append(sheet("canada", "Canada desk", '<div class="canada"><ul>' + "".join(f"<li>{e(x)}</li>" for x in can) + "</ul></div>"))

    # Around the world
    world = [w for w in d.get("world", []) if w.get("region") and w.get("text")]
    if world:
        w0 = world[0]
        more_rows.append(more_row("world", "Around the world",
                              f'<span class="sum-t">{e(w0["region"])}: {e(_first_sentence(w0["text"], 100))}</span>'))
        sheets.append(sheet("world", "Around the world", '<div class="world">' + "".join(
            f'<div class="wrow"><div class="wr">{e(w["region"])}</div><p>{e(w["text"])}</p></div>' for w in world) + "</div>"))

    # Research desk: one company, both sides, no rating
    rd = d.get("research") or {}
    sec = d.get("sector") or {}
    if rd.get("company"):
        name = rd["company"] if not rd.get("ticker") or f"({rd['ticker']})" in rd["company"] else f"{rd['company']} ({rd['ticker']})"
        more_rows.append(more_row("research", "Research desk",
                                  f'<span class="sum-t">{e(name)}. '
                                  f'{e(_first_sentence(rd.get("what", ""), 120))}</span>'))
        li = lambda xs: "".join(f"<li>{e(x)}</li>" for x in xs if x)
        inner = (f'<div class="rd-head"><h3>{e(name)}</h3><p>{e(rd.get("what", ""))}</p></div>'
                 f'<div class="rd-cases"><div class="rd-bull"><div class="rd-h">Bull case</div><ul>{li(rd.get("bull", []))}</ul></div>'
                 f'<div class="rd-bear"><div class="rd-h">Bear case</div><ul>{li(rd.get("bear", []))}</ul></div></div>')
        if rd.get("metric"):
            inner += f'<div class="rd-box"><div class="rd-h">Metric to watch</div><p>{e(rd["metric"])}</p></div>'
        if rd.get("question"):
            inner += f'<div class="rd-box"><div class="rd-h">The analyst\'s question</div><p>{e(rd["question"])}</p></div>'
        if sec.get("name") and sec.get("read"):
            inner += f'<div class="rd-box"><div class="rd-h">Sector in focus: {e(sec["name"])}</div><p>{e(sec["read"])}</p></div>'
        inner += (f'<p class="rd-note">This is how analysts frame a debate, not a recommendation. '
                  f'<a href="{root}learn.html">Practise stock pitches in Learn</a></p>')
        sheets.append(sheet("research", "Research desk", f'<div class="rdesk">{inner}</div>'))

    # Interview line (one per track)
    take = re.sub(r"^\s*If someone asks you about markets today:\s*", "", d.get("takeaway", ""), flags=re.I)
    take = take[:1].upper() + take[1:]
    lines = [x for x in [("ib", "Investment Banking", d.get("takeaway_ib") or take), ("markets", "ER & Markets", take),
                         ("consulting", "Consulting", d.get("takeaway_consulting", "")),
                         ("accounting", "Accounting", d.get("takeaway_accounting", ""))] if x[2]]
    quote = ""
    if lines:
        prev = "".join(f'<span class="lprev" data-k="{k}"{"" if i == 0 else " hidden"}>{e(_first_sentence(t, 220))}</span>'
                       for i, (k, _, t) in enumerate(lines))
        quote = (f'<section class="sec" aria-label="Your interview line"><div class="sech"><h2>Your interview line</h2></div>'
                 f'<button class="quote lv-card" type="button" data-open="line"><span>{prev}<span class="qm">Copy or practise it</span></span>{ARROW}</button></section>')
        seg = "".join(f'<button type="button" class="lseg" data-k="{k}" aria-pressed="{"true" if i == 0 else "false"}">{lab}</button>'
                      for i, (k, lab, _) in enumerate(lines)) if len(lines) > 1 else ""
        quotes = "".join(f'<blockquote class="lq" data-k="{k}"{"" if i == 0 else " hidden"}>{e(t)}</blockquote>'
                         for i, (k, _, t) in enumerate(lines))
        sheets.append(sheet("line", "Your interview line",
                            f'<div class="line">{f"<div class='lsegs tabrow' role=group aria-label=Track>{seg}</div>" if seg else ""}{quotes}'
                            f'<div class="acts"><button class="btn copyline" type="button">Copy</button>'
                            f'<a class="btn ghost" href="{root}learn.html">Practise</a></div></div>'))

    # Words to know (Intern version)
    gl = [g for g in d.get("glossary", []) if g.get("term")]
    if gl:
        more_rows.append(more_row("words", "Words to know",
                              f'<span class="sum-t">{", ".join(e(g["term"]) for g in gl[:4])}</span>'))
        sheets.append(sheet("words", "Words to know", '<div class="gloss">' + "".join(
            f'<div class="gterm"><h3>{e(g["term"])}</h3><p>{e(g.get("meaning", ""))}</p></div>' for g in gl) + "</div>"))

    # Sources: a short list at the bottom, and the rest one tap away
    src_sec = ""
    if srcs:
        rest = ""
        if len(srcs) > SOURCES_SHOWN:
            rest = f'<button class="lv-text" type="button" data-open="sources">All {len(srcs)} sources</button>'
            sheets.append(sheet("sources", "Sources", sources_html(srcs, rec["iso"])))
        src_sec = (f'<section class="sec full" aria-label="Sources"><div class="sech"><h2>Sources</h2></div>'
                   f'{sources_html(srcs[:SOURCES_SHOWN], rec["iso"])}{rest}</section>')

    grid = (f'<section class="sec" aria-label="Sections"><div class="sech"><h2>More from today</h2></div>'
            f'<div class="lv-list">{"".join(more_rows)}</div></section>')
    check = check_html(rec, d, level, practice=bool(root))  # XP only on the Today page
    if moved and quote:
        markets = markets.replace('class="sec"', 'class="sec tall"', 1)
    return f'<div class="day">{hero}{note}{markets}{moved}{quote}{check}{grid}{src_sec}{"".join(sheets)}</div>'


def _prefix_ids(markup, pre):
    return re.sub(r'\b(id|aria-controls|aria-labelledby|data-open|for)="([^"]+)"',
                  lambda m: f'{m.group(1)}="{pre}{m.group(2)}"', markup)


def day_body(rec, root):
    levels = rec.get("levels") or {}
    if not levels:
        return _day_variant(rec, root)
    parts = []
    for l in LEVELS:
        d = levels.get(l) or levels.get("analyst")
        r2 = dict(rec, data=d)
        edition = f'<div class="ed">{LEVEL_NAMES[l]} edition<a href="{root}settings.html">Change</a></div>'
        inner = _prefix_ids(_day_variant(r2, root, l, edition), f"{l}-")
        parts.append(f'<div class="lvlv" data-level="{l}"{"" if l == "analyst" else " hidden"}>{inner}</div>')
    return "".join(parts)


def short_date(iso):
    return dt.date.fromisoformat(iso).strftime("%a, %b %-d")


def build_site(site_dir, iso, today, nums, written, demo, data=None, levels=None):
    import json
    days = site_dir / "days"
    days.mkdir(parents=True, exist_ok=True)
    (site_dir / ".nojekyll").write_text("")

    rec = {"iso": iso, "today": today, "nums": nums, "written": written,
           "demo": demo, "data": data, "levels": levels}
    (days / f"{iso}.json").write_text(json.dumps(rec), encoding="utf-8")

    render_site(site_dir)


def render_site(site_dir):
    """Rebuild every page from the saved days. Costs nothing: no AI or data calls."""
    import json
    days = site_dir / "days"
    (site_dir / ".nojekyll").write_text("")

    def pill(iso):  # the page turns the date into "Today" or "Yesterday" when it is
        return f'<span class="pill" data-day="{iso}">{short_date(iso)}</span>'

    records = []
    for f in sorted(days.glob("*.json"), reverse=True):
        r = json.loads(f.read_text(encoding="utf-8"))
        records.append(r)
    add_history(records)
    last = None
    for r in reversed(records):  # oldest first: each day without a written brief points back to the last one with it
        r["last_full"] = last
        if r.get("levels") or (r.get("data") or {}).get("headline"):
            last = r["iso"]
    for r in records:
        (days / f"{r['iso']}.html").write_text(
            page(f"{SITE_NAME}: {r['today']}", day_body(r, "../"), "../", "archive", wide=True)
            .replace("{datepill}", pill(r["iso"])), encoding="utf-8")

    latest = records[0]
    (site_dir / "index.html").write_text(
        page(SITE_NAME, day_body(latest, ""), "", "today", wide=True).replace("{datepill}", pill(latest["iso"])),
        encoding="utf-8")

    # network.html is its own file (uploaded to docs/), so it isn't rebuilt here

    months = {}
    for r in records:
        d = r.get("data") or parse_brief(r.get("written", "")) or parse_markdown_brief(r.get("written", "")) or {}
        _, chip = _chg(r["nums"].get("S&P 500"))
        day = f'<span class="d" data-day="{r["iso"]}" data-noyear>{short_date(r["iso"])}</span>'
        head = f'<span class="h">{html.escape(d["headline"])}</span>' if d.get("headline") else ""
        months.setdefault(dt.date.fromisoformat(r["iso"]).strftime("%B %Y"), []).append(
            f'<a class="arow{"" if head else " bare"}" href="days/{r["iso"]}.html"><span>{head}{day}</span>{chip}</a>')
    groups = "".join(f'<section class="month"><h2>{m}</h2>'
                     f'<div class="lv-list">{"".join(rows)}</div></section>' for m, rows in months.items())
    (site_dir / "archive.html").write_text(
        page(f"{SITE_NAME}: Archive", f'<div class="archive"><h1 class="lv-title">Archive</h1>'
             f'<p>How the S&amp;P 500 moved each day</p>{groups}</div>',
             "", "archive", wide=True, desc="Every past market brief for finance students, by month.").replace("{datepill}", ""), encoding="utf-8")
    print(f"  website updated ({len(records)} days)")


def resolve_market_calls(nums):
    """Score the daily market calls for the latest S&P 500 close. Needs SUPABASE_URL and SUPABASE_SERVICE_KEY."""
    url, key = os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_SERVICE_KEY")
    spx = None
    if os.getenv("FRED_API_KEY"):
        try:
            v, p, d = fred_latest_two("SP500", os.getenv("FRED_API_KEY"))
            spx = {"value": v, "prev": p, "asof": d}
        except Exception as e:
            print(f"  ! S&P 500 close for market calls: {safe_err(e)}", file=sys.stderr)
    if not (url and key):
        print("  (market calls not scored: SUPABASE_URL / SUPABASE_SERVICE_KEY not set)")
        return
    if not spx or not re.match(r"^\d{4}-\d{2}-\d{2}$", str(spx.get("asof", ""))):
        print("  ! market calls not scored: no dated S&P 500 close", file=sys.stderr)
        return
    headers = {"apikey": key, "Content-Type": "application/json"}
    if key.startswith("eyJ"):  # older-style keys also need this header
        headers["Authorization"] = f"Bearer {key}"
    went_up = spx["value"] > spx["prev"]
    try:
        r = requests.post(f"{url.rstrip('/')}/rest/v1/rpc/resolve_market_calls", headers=headers,
                          json={"p_date": spx["asof"], "p_up": went_up}, timeout=TIMEOUT)
        if r.status_code == 200:
            print(f"  market calls for {spx['asof']} scored ({'up' if went_up else 'down'} day): {r.text} calls")
        else:
            print(f"  ! market call scoring failed {r.status_code}: {r.text[:200]}", file=sys.stderr)
    except Exception as e:
        print(f"  ! market call scoring failed: {e}", file=sys.stderr)


BRIEF_VERSION = "2027-01-02e"

# Shown on the site and in the email when there's no written brief that day
NO_BRIEF = "Only the market numbers are available for this day."


def step_output(name, value):
    """Pass a value to the later steps of the GitHub Actions run."""
    if os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"{name}={value}\n")


def report_problems(problems):
    """Print what went wrong. Returns the exit code: 1 turns the Actions run red, so GitHub emails about it."""
    if not problems:
        return 0
    if any("credit balance is too low" in p for p in problems):
        problems = ["The Anthropic account is out of credits. Add credits in the Anthropic Console "
                    "(Plans & Billing), then run the workflow again."] + problems
    print("The brief has problems:", file=sys.stderr)
    for p in problems:
        p = " ".join(p.split())
        print(f"  ! {p}", file=sys.stderr)
        if os.getenv("GITHUB_ACTIONS"):
            print("::error title=Morning brief::" + p.replace("%", "%25"))
    return 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", action="store_true", help="also build the website in demo mode")
    ap.add_argument("--demo", action="store_true", help="use sample numbers")
    ap.add_argument("--no-email", action="store_true")
    ap.add_argument("--rebuild-site", action="store_true",
                    help="only rebuild the website from saved days (no AI, data or email; costs nothing)")
    args = ap.parse_args()

    if args.rebuild_site:
        print(f"brief.py version {BRIEF_VERSION}")
        site_dir = Path(os.getenv("SITE_DIR") or Path(__file__).parent / "docs")
        render_site(site_dir)
        step_output("publish", "yes")
        print("  site-only rebuild done (no AI, no email)")
        return 0

    today = dt.date.today().strftime("%A, %B %d, %Y")
    print(f"brief.py version {BRIEF_VERSION}")
    print("Fetching numbers...")
    nums = get_numbers(demo=args.demo)
    table = numbers_table(nums)
    if not args.demo:
        resolve_market_calls(nums)

    print("Writing brief...")
    problems = []  # anything here makes the run fail at the end, after the numbers are out
    try:
        written, sources, story_links = write_with_claude(table, today, problems) or (None, [], {})
        if not written and not args.demo:
            problems.append("No written brief: " + ("Claude sent back an empty reply." if os.getenv("ANTHROPIC_API_KEY")
                                                    else "the ANTHROPIC_API_KEY secret is missing."))
    except Exception as e:
        problems.append(f"No written brief: {safe_err(e)}")
        written = None
    data = None
    research = None
    if written:
        print(f"  {len(sources)} sources collected")
        if not sources:
            print("  ! no web page was cited, so this brief has no Sources list", file=sys.stderr)
        written = CITE_RE.sub("", written)
        research = written
        print("Formatting brief for the app...")
        try:
            data = structure_brief(written, "analyst", problems)
        except Exception as e:
            problems.append(f"The formatting step failed: {safe_err(e)}")
        if not data:
            data = parse_brief(written)  # in case the reply was already structured
        if not data:
            data = parse_markdown_brief(written)
            if data:
                print("  used the backup formatter (no AI needed)")
    levels = {}
    if data:
        data = tidy_brief(data)
        levels["analyst"] = data
        for lvl in ("intern", "partner"):
            try:
                d_l = structure_brief(research, lvl, problems)
                if d_l and (d_l.get("stories") or d_l.get("mood")):
                    levels[lvl] = d_l
                    print(f"  {lvl} version OK")
                else:
                    raise RuntimeError("empty")
            except Exception as e:
                problems.append(f"The {LEVEL_NAMES[lvl]} version failed, so it shows the Analyst text: {safe_err(e)}")
                levels[lvl] = data
    for d in levels.values():
        add_sources(d, sources, story_links)
    if data:
        written = brief_markdown(data)
        print(f"  formatted OK: {len(data['stories'])} stories, {len(data['deals'])} deals")
    elif written:
        problems.append("The written brief couldn't be formatted, so the site shows it as plain text.")
        if looks_like_json(written):
            written = "_Today's written brief couldn't be formatted. The numbers above are still current._"
        elif sources:
            written += "\n\n" + "\n".join(sources_markdown(sources))
    else:
        written = NO_BRIEF

    demo_note = "\n\n> Sample numbers (demo mode), not real market data.\n" if args.demo else ""
    brief = (f"# Morning Brief: {today}{demo_note}\n\n{table}\n\n{written}\n\n"
             "---\n_For education only. Not investment advice._\n")

    out_dir = Path(__file__).parent / "briefs"
    out_dir.mkdir(exist_ok=True)
    path = out_dir / f"{dt.date.today().isoformat()}{'-demo' if args.demo else ''}.md"
    path.write_text(brief, encoding="utf-8")
    print(f"  saved {path}")

    html_body = build_html(today, nums, written, args.demo)
    (out_dir / path.name.replace(".md", ".html")).write_text(html_body, encoding="utf-8")

    if not args.demo or args.site:
        site_dir = Path(os.getenv("SITE_DIR") or Path(__file__).parent / "docs")
        try:
            build_site(site_dir, dt.date.today().isoformat(), today, nums, written, args.demo, data,
                       levels=levels or None)
            step_output("publish", "yes")
        except Exception as e:
            problems.append(f"The website wasn't updated: {safe_err(e)}")

    if not args.no_email:
        send_email(f"Morning Brief: {today}", brief, html_body)
    return report_problems(problems)


if __name__ == "__main__":
    sys.exit(main())
