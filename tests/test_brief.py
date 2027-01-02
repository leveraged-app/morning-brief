"""Checks that the brief never shows the AI talking about the brief itself.

Run with: python -m unittest discover tests
Nothing here calls an API, sends an email or changes the site. The lines come from real saved days.
"""
import json
import os
import re
import sys
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import brief  # noqa: E402

# the whole line is about the brief or its sources, so nothing of it may show
ALL_META = [
    "The Markets interview line is not included in the brief; see the story interviews above.",
    "The brief is cut off after the Canada story, so the interview takeaway is missing.",
    "I could not confirm European market moves from my sources, so I won't guess.",
    "Could not confirm Asian market moves from my sources, so no view is offered.",
    "The TSX level was not available this morning.",
    "I found no confirmed Asian closes.",
    "No confirmed Asian closes found.",
    "Today's European market moves could not be confirmed from sources.",
    "I did not confirm any new Canadian M&A deals today.",
    "I didn't find the figures against estimates.",
    "The figures against estimates were not found.",
    "Figures against estimates not found; read-through limited to positive price reaction.",
    "Size: not disclosed in the sources I found.",
    "The sources I found do not report a per-share price or premium.",
    "My sources did not give the structure.",
    "N/A", "Not available.", "Not included", "None", "TBD", "-",
]

# real news that uses similar words, so it must stay exactly as written
REAL_NEWS = [
    "Treasury yields push back above 5% on Fed hike bets",
    "If someone asks you about markets today: I don't see the Fed cutting while oil is above $80.",
    "A hot AI listing did not lift the wider market, which suggests buyers are more selective.",
    "The likely driver is the repricing toward a Fed hike, though no source ties the two directly.",
    "Double Eagle drilling portfolio (reported, not confirmed)",
    "People from the sources familiar with the talks said a bid could come this week.",
    "The jobs report was not available because of the government shutdown, so traders leaned on private data.",
    "Reports of strikes could not be independently verified, and oil held its gains.",
    "The brief selloff faded by noon.",
    "Canada draws power from renewable sources, which limits the hit from gas prices.",
    "Terms were not disclosed.",
    "I can't justify a higher multiple when the risk-free rate is above 5%.",
    "U.S. Treasury yields rose. Banks gained.",
]


def sample(**over):
    d = {"headline": "Stocks slip", "mood": "Risk-off.", "stories": [
            {"title": f"Story {i}", "tag": "Stocks", "why_happened": f"Cause {i}.", "why_matters": f"Effect {i}.",
             "interview": f"Line {i}.", "full": ""} for i in range(3)],
         "deals": [], "results": [], "calendar": [], "calendar_note": "", "canada": ["The loonie fell 0.3%."],
         "research": {}, "sector": {}, "world": [{"region": "Europe", "text": "Banks led."}], "glossary": [], "sources": [],
         "takeaway": "Markets view.", "takeaway_ib": "Deal view.", "takeaway_consulting": "Strategy view.",
         "takeaway_accounting": "Audit view."}
    d.update(over)
    return d


def show(d, level="analyst"):
    nums = {k: None for k in brief.ORDER} if isinstance(brief.ORDER, list) else {}
    return brief._day_variant({"iso": "2027-01-01", "nums": nums, "data": d, "written": ""}, "", level)


class MetaText(unittest.TestCase):
    def test_lines_about_the_brief_are_removed(self):
        for t in ALL_META:
            with self.subTest(t):
                self.assertEqual(brief.drop_meta(t), "")

    def test_real_news_is_kept(self):
        for t in REAL_NEWS:
            with self.subTest(t):
                self.assertEqual(brief.drop_meta(t), t)

    def test_only_the_bad_sentence_goes(self):
        self.assertEqual(brief.drop_meta("The TSX level was not available this morning. Canadian yields rose with US bonds."),
                         "Canadian yields rose with US bonds.")
        self.assertEqual(brief.drop_meta("TJX and Target shares rose. I didn't find the figures against estimates."),
                         "TJX and Target shares rose.")

    def test_dates_to_confirm_become_expected(self):
        d = brief.tidy_brief(sample(calendar=[{"time": "Fri, Jan 8, 8:30 AM (expected, please confirm)", "event": "Jobs report"},
                                              {"time": "Later in January (dates to confirm)", "event": "Fed meeting"}]))
        self.assertEqual([c["time"] for c in d["calendar"]], ["Fri, Jan 8, 8:30 AM (expected)", "Later in January (expected)"])


class Sections(unittest.TestCase):
    bad = "I could not confirm this from my sources, so I won't guess."

    def test_tidy_does_not_change_the_saved_day(self):
        d = sample(takeaway=ALL_META[0]); before = json.dumps(d)
        brief.tidy_brief(d)
        self.assertEqual(json.dumps(d), before)

    def test_missing_line_shows_the_others(self):
        out = show(sample(takeaway=ALL_META[0]))
        self.assertIn("Your interview line", out)
        self.assertIn("Deal view.", out)
        self.assertNotIn("not included", out)
        self.assertNotIn("ER &amp; Markets", out)

    def test_sections_with_nothing_left_are_hidden(self):
        out = show(sample(takeaway=ALL_META[0], takeaway_ib="", takeaway_consulting="", takeaway_accounting="N/A",
                          canada=["The TSX level was not available this morning."], world=[{"region": "Europe", "text": self.bad}],
                          research={"company": "Nvidia", "what": "Chips.", "bull": ["Cheap."], "bear": [self.bad]}))
        for title in ("Your interview line", "Canada desk", "Around the world", "Research desk"):
            self.assertNotIn(title, out)
        self.assertIn("What moved", out)

    def test_empty_calendar_gets_a_calm_line(self):
        out = show(sample(calendar_note="Nothing is scheduled today in the brief's 'Already out today' section. Upcoming events are listed below."))
        self.assertIn("Nothing major on the calendar today.", out)
        self.assertNotIn("listed below", out)

    def test_unknown_deal_size(self):
        d = brief.tidy_brief(sample(deals=[{"buyer": "A", "target": "B", "value": "Size: not disclosed in the sources I found."}]))
        self.assertEqual(d["deals"][0]["value"], "Undisclosed")

    def test_odd_shapes_do_not_crash(self):
        show(sample(canada=None, world=["text"], research=None, stories=[None, {"title": "Only a title"}], takeaway=None, calendar=["x"]))

    def test_every_saved_day_is_clean(self):
        rx = re.compile(r"not included in the brief|my sources|won't guess|cut off|not available this morning|the sources I|brief&#x27;s|found no confirmed", re.I)
        for f in sorted((ROOT / "docs" / "days").glob("*.json")):
            r = json.loads(f.read_text(encoding="utf-8"))
            if not r.get("levels"):
                continue
            with self.subTest(f.name):
                self.assertIsNone(rx.search(brief.day_body(r, "../")))


class Reply:
    status_code, text = 200, ""
    def __init__(self, d): self.d = d
    def json(self): return {"content": [{"type": "tool_use", "input": self.d}]}


class Writing(unittest.TestCase):
    """The AI is replaced by saved replies, so nothing is sent."""
    def run_with(self, *replies, level="analyst"):
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test"}), \
             mock.patch.object(brief.requests, "post", side_effect=[x if isinstance(x, Exception) else Reply(x) for x in replies]) as post:
            return brief.structure_brief("## Mood\nRisk-off.", level), post

    def test_every_line_is_asked_for(self):
        self.assertTrue(set(brief.TAKEAWAYS) <= set(brief.BRIEF_SCHEMA["required"]))

    def test_complete_brief_makes_no_extra_call(self):
        d, post = self.run_with(sample())
        self.assertEqual(post.call_count, 1)

    def test_missing_lines_are_written(self):
        d, post = self.run_with(sample(takeaway=ALL_META[0], takeaway_consulting=""),
                                {"takeaway": "Stocks fell as yields rose.", "takeaway_consulting": "Hedge fuel costs."})
        self.assertEqual(d["takeaway"], "Stocks fell as yields rose.")
        self.assertEqual(d["takeaway_consulting"], "Hedge fuel costs.")
        self.assertEqual(d["takeaway_ib"], "Deal view.")
        self.assertEqual(post.call_args.kwargs["json"]["tools"][0]["input_schema"]["required"], ["takeaway", "takeaway_consulting"])

    def test_a_second_bad_answer_or_an_error_leaves_it_empty(self):
        for second in ({"takeaway": "The Markets line is not available."}, RuntimeError("offline")):
            d, post = self.run_with(sample(takeaway=ALL_META[0]), second)
            self.assertEqual(d["takeaway"], "")
            self.assertEqual(post.call_count, 2)


def events(message):
    """The pieces the API streams for one reply: text, links and search words arrive bit by bit."""
    yield {"type": "message_start", "message": {"role": "assistant", "content": [], "stop_reason": None, "usage": {"output_tokens": 1}}}
    for i, block in enumerate(message["content"]):
        start, bits = dict(block), []
        if block["type"] == "text":
            start.update(text="")
            start.pop("citations", None)
            bits = [{"type": "text_delta", "text": block["text"][n:n + 9]} for n in range(0, len(block["text"]), 9)]
            bits += [{"type": "citations_delta", "citation": c} for c in block.get("citations", [])]
        elif block["type"] == "thinking":
            start.update(thinking="", signature="")
            bits = [{"type": "thinking_delta", "thinking": block["thinking"]}, {"type": "signature_delta", "signature": block["signature"]}]
        elif block.get("input"):
            start.update(input={})
            words = json.dumps(block["input"])
            bits = [{"type": "input_json_delta", "partial_json": x} for x in ("", words[:7], words[7:])]
        yield {"type": "content_block_start", "index": i, "content_block": start}
        yield {"type": "ping"}
        for bit in bits:
            yield {"type": "content_block_delta", "index": i, "delta": bit}
        yield {"type": "content_block_stop", "index": i}
    end = {"stop_reason": message["stop_reason"], **({"container": message["container"]} if "container" in message else {})}
    yield {"type": "message_delta", "delta": end, "usage": message.get("usage") or {"output_tokens": 9}}
    yield {"type": "message_stop"}


def lines(pieces):
    for e in pieces:
        yield from (f"event: {e['type']}".encode(), b"data: " + json.dumps(e, ensure_ascii=False).encode(), b"")


def streamed(message):
    """What requests.post gives back for a streamed reply."""
    r = mock.MagicMock(status_code=200)
    r.__enter__.return_value = r
    r.iter_lines.return_value = lines(events(message))
    return r


class LongWrite(unittest.TestCase):
    """A written brief can take longer than any one timeout. Here 300 seconds of the API's time pass in one second."""
    FASTER = 300
    TEXT = "## Headline\nStocks slip – “calm” day\n" + "The market moved. " * 20

    def api(self, seconds, ending=None):
        """A stand-in for the API, on this computer: silent until it's done, unless the reply is streamed."""
        message, pause, asked = {"content": [{"type": "text", "text": self.TEXT}], "stop_reason": "end_turn"}, seconds / self.FASTER, []

        class Api(BaseHTTPRequestHandler):
            def do_POST(self):
                asked.append(json.loads(self.rfile.read(int(self.headers["content-length"]))))
                try:
                    if not asked[-1].get("stream"):
                        time.sleep(pause)
                        out = [json.dumps(message).encode()]
                    else:
                        out = [x + b"\n" for x in lines(ending or events(message))]
                    self.send_response(200)
                    self.end_headers()
                    for x in out:
                        self.wfile.write(x)
                        self.wfile.flush()
                        time.sleep(pause / len(out))
                except OSError:
                    pass  # the brief gave up waiting

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Api)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        post = brief.requests.post

        def local(url, timeout, **kw):
            waits = tuple(t / self.FASTER for t in timeout) if isinstance(timeout, tuple) else timeout / self.FASTER
            return post(f"http://127.0.0.1:{server.server_port}", timeout=waits, **kw)

        for patch in (mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test", "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"}),
                      mock.patch.object(brief.requests, "post", local)):
            patch.start()
            self.addCleanup(patch.stop)
        return asked

    def test_fifteen_minutes_of_writing_still_arrives(self):
        asked, problems = self.api(900), []
        text, _, _ = brief.write_with_claude("t", "today", problems)
        self.assertEqual(text, self.TEXT.strip())
        self.assertEqual(problems, [])
        self.assertEqual(len(asked), 1)

    def test_a_reply_that_breaks_off_is_an_error(self):
        whole = list(events({"content": [{"type": "text", "text": self.TEXT}], "stop_reason": "end_turn"}))
        for name, ending in (("the line drops", whole[:8]),
                             ("the API reports a problem", whole[:8] + [{"type": "error", "error": {"type": "overloaded_error", "message": "Overloaded"}}])):
            with self.subTest(name):
                self.api(3, ending)
                with self.assertRaises(RuntimeError):
                    brief.write_with_claude("t", "today", [])


class CutOff(unittest.TestCase):
    """A reply that stops before the end must be reported, so the daily run turns red."""
    def problems_for(self, call, stop, block):
        message = {"content": [block], "stop_reason": stop, "usage": {"output_tokens": 9}}
        problems = []
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test"}), \
             mock.patch.object(brief.requests, "post", side_effect=lambda *a, **kw: self.reply(message, kw)):
            self.assertTrue(call(problems))  # what did arrive is still used
        return problems

    @staticmethod
    def reply(message, sent):
        return streamed(message) if sent["json"].get("stream") else mock.Mock(status_code=200, **{"json.return_value": message})

    def test_writing(self):
        for stop, count in (("end_turn", 0), ("max_tokens", 1), ("pause_turn", 1)):
            with self.subTest(stop):
                got = self.problems_for(lambda p: brief.write_with_claude("t", "today", p), stop, {"type": "text", "text": "## Mood"})
                self.assertEqual(len(got), count)

    def write(self, *replies):
        posts = [streamed(x) for x in replies]
        problems = []
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test"}), \
             mock.patch.object(brief.requests, "post", side_effect=posts) as post:
            return brief.write_with_claude("t", "today", problems)[0], problems, post

    def test_a_paused_search_carries_on(self):
        first = [{"type": "text", "text": "## Headline\nStocks slip\n"}, {"type": "server_tool_use", "id": "a", "name": "web_search", "input": {"query": "stocks"}},
                 {"type": "thinking", "thinking": "Hm", "signature": "s"}, says("Yields rose.\n", CNBC)]
        text, problems, post = self.write({"content": first, "stop_reason": "pause_turn", "container": {"id": "c1"}},
                                          {"content": [{"type": "text", "text": "## Mood\nCalm."}], "stop_reason": "end_turn"})
        self.assertIn("Stocks slip", text)
        self.assertIn("Calm.", text)
        self.assertEqual(problems, [])
        sent = [c.kwargs["json"] for c in post.call_args_list]
        self.assertEqual(len(sent[0]["messages"]), 1)
        self.assertEqual(sent[1]["messages"][1:], [{"role": "assistant", "content": first}])
        self.assertEqual(sent[1]["container"], "c1")

    def test_endless_pauses_stop_and_are_reported(self):
        paused = {"content": [{"type": "text", "text": "## Mood"}], "stop_reason": "pause_turn"}
        _, problems, post = self.write(*[paused] * 9)
        self.assertEqual(post.call_count, brief.MAX_RESUMES + 1)
        self.assertEqual(len(problems), 1)

    def test_each_level(self):
        for level in brief.LEVEL_NAMES:
            for stop, count in (("tool_use", 0), ("max_tokens", 1)):
                with self.subTest(level=level, stop=stop):
                    got = self.problems_for(lambda p: brief.structure_brief("## Mood", level, p), stop, {"type": "tool_use", "input": sample()})
                    self.assertEqual(len(got), count)


def found(url, title="", age=None):
    return {"type": "web_search_result", "url": url, "title": title, "page_age": age, "encrypted_content": "x"}


def says(text, *urls):
    b = {"type": "text", "text": text}
    if urls:
        b["citations"] = [{"type": "web_search_result_location", "url": u, "title": "", "cited_text": "PRIVATE QUOTE"} for u in urls]
    return b


CNBC, MANILA, FED = ("https://www.cnbc.com/2026/12/31/stocks.html", "https://www.manilatimes.net/2026/12/31/oil/1",
                     "https://www.federalreserve.gov/newsevents.htm?utm_source=x")
REPLY = [
    says("I'll look at the markets."),
    {"type": "server_tool_use", "id": "a", "name": "web_search", "input": {"query": "stocks"}},
    {"type": "web_search_tool_result", "tool_use_id": "a", "content": [
        found(CNBC, "Stocks slip &amp; yields climb - CNBC", "December 31, 2026"), found(MANILA, "Oil jumps | The Manila Times", "2 days ago"),
        found(FED, "Federal Reserve Board - News", "January 9, 2030"), found("https://unused.example.com/a", "Never used")]},
    {"type": "web_search_tool_result", "tool_use_id": "b", "content": {"type": "web_search_tool_result_error", "error_code": "max_uses_exceeded"}},
    says("## Sources\n1. https://federalreserve.gov/newsevents.htm\n2. https://invented.example.com/story\n\n"),
    says("## Headline\nStocks slip\n\n## What moved and why\n**Stocks slip** [Stocks]\nWhy it happened: "), says("Yields rose.", CNBC),
    says("\nFull story: "), says("More on yields.", CNBC, "https://made-up.example.com/x"),
    says("\n\n**Oil jumps** [Energy]\nWhy it happened: "), says("Supply fears.", MANILA),
    says("\n\n## Canada corner\n- "), says("The loonie fell.", MANILA),
]
JAN1 = brief.dt.date(2027, 1, 1)


class Sources(unittest.TestCase):
    """Links may only come from real search results, never from text the AI typed."""
    def test_only_pages_that_were_found_and_used(self):
        src, _ = brief.collect_sources(REPLY, JAN1)
        self.assertEqual([x["url"] for x in src], [CNBC, MANILA, FED])
        self.assertNotIn("PRIVATE QUOTE", json.dumps(src))

    def test_publisher_title_and_date(self):
        src, _ = brief.collect_sources(REPLY, JAN1)
        self.assertEqual([(x["publisher"], x["title"], x["date"]) for x in src], [
            ("CNBC", "Stocks slip & yields climb", "2026-12-31"), ("The Manila Times", "Oil jumps", "2026-12-30"),
            ("Federal Reserve", "Federal Reserve Board - News", "")])  # a date in the future is left out

    def test_unknown_sites_show_their_address(self):
        x = brief.make_source(found("https://www.small-blog.co.uk/p", "Why oil rose - and what's next"), JAN1)
        self.assertEqual((x["publisher"], x["title"]), ("small-blog.co.uk", "Why oil rose - and what's next"))

    def test_each_story_gets_its_own_links(self):
        src, stories = brief.collect_sources(REPLY, JAN1)
        self.assertEqual(stories, {"stocksslip": [CNBC], "oiljumps": [MANILA]})
        d = sample(stories=[{"title": "Stocks slip", "why_matters": "x"}, {"title": "A reworded title", "why_matters": "y"}])
        brief.add_sources(d, src, stories)
        self.assertEqual([st["sources"] for st in d["stories"]], [[CNBC], []])

    def test_no_search_results_means_no_sources(self):
        self.assertEqual(brief.collect_sources([says("## Sources\n[Reuters](https://www.reuters.com/x)")], JAN1), ([], {}))

    def test_a_brief_cut_off_early_still_has_its_sources(self):
        src, _ = brief.collect_sources(REPLY[:7], JAN1)
        self.assertEqual([x["url"] for x in src], [CNBC, FED])

    def test_writing_returns_them_and_drops_the_typed_list(self):
        r = streamed({"content": REPLY, "stop_reason": "end_turn"})
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test"}), mock.patch.object(brief.requests, "post", return_value=r):
            text, src, _ = brief.write_with_claude("", "", [])
        self.assertEqual(len(src), 3)
        self.assertNotIn("http", text)
        self.assertIn("## Headline\nStocks slip", text)
        self.assertIn("The loonie fell.", text)

    def test_page(self):
        self.assertNotIn("Sources", show(sample()))  # hidden when there are none
        src, stories = brief.collect_sources(REPLY, JAN1)
        d = sample(stories=[{"title": "Stocks slip", "why_matters": "x"}])
        brief.add_sources(d, src, stories)
        page = show(d)
        self.assertIn('target="_blank" rel="noopener"', page)
        self.assertIn("CNBC, Dec 31, 2026", page)
        self.assertIn('data-open="src1"', page)
        self.assertNotIn('data-open="sources"', page)  # three links fit, so there's nothing more to open
        many = [dict(src[0], url=f"https://a.com/{i}") for i in range(9)]
        self.assertIn("All 9 sources", show(sample(sources=many)))

    def test_hostile_titles_and_links_are_harmless(self):
        bad = [{"url": "javascript:alert(1)", "title": "x"}, {"url": 'https://a.com/"><script>', "title": "<script>alert(1)</script>"}, "text", {"url": None}]
        page = show(sample(sources=bad))
        self.assertNotIn("<script>", page)
        self.assertNotIn("javascript:", page)
        md = "\n".join(brief.sources_markdown([{"title": "A [b] c", "url": "https://a.com/x_(y)", "publisher": "A"}]))
        self.assertIn("1. [A (b) c](https://a.com/x_%28y%29), A", md)


if __name__ == "__main__":
    unittest.main()
