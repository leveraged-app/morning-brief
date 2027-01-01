"""Checks that the brief never shows the AI talking about the brief itself.

Run with: python -m unittest discover tests
Nothing here calls an API, sends an email or changes the site. The lines come from real saved days.
"""
import json
import os
import re
import sys
import unittest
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



class CutOff(unittest.TestCase):
    """A reply that stops before the end must be reported, so the daily run turns red."""
    def problems_for(self, call, stop, block):
        reply = mock.Mock(status_code=200, text="")
        reply.json.return_value = {"content": [block], "stop_reason": stop, "usage": {"output_tokens": 9}}
        problems = []
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test"}), \
             mock.patch.object(brief.requests, "post", return_value=reply):
            self.assertTrue(call(problems))  # what did arrive is still used
        return problems

    def test_writing(self):
        for stop, count in (("end_turn", 0), ("max_tokens", 1), ("pause_turn", 1)):
            with self.subTest(stop):
                got = self.problems_for(lambda p: brief.write_with_claude("t", "today", p), stop, {"type": "text", "text": "## Mood"})
                self.assertEqual(len(got), count)

    def test_each_level(self):
        for level in brief.LEVEL_NAMES:
            for stop, count in (("tool_use", 0), ("max_tokens", 1)):
                with self.subTest(level=level, stop=stop):
                    got = self.problems_for(lambda p: brief.structure_brief("## Mood", level, p), stop, {"type": "tool_use", "input": sample()})
                    self.assertEqual(len(got), count)


if __name__ == "__main__":
    unittest.main()
