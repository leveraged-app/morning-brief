"""Every lesson in Learn is the same length. learn.html fills short ones from their own unit, so the unit must have enough to lend."""
import json
import re
import unittest
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"
HTML = (DOCS / "learn.html").read_text(encoding="utf-8")
UNITS = json.loads(re.search(r"^const DATA = (.*?);?$", HTML, re.M).group(1))
# Units written from 2027 on sit in DATA_2, one per line
ADDED = [json.loads(line.rstrip(",")) for line in re.search(r"^const DATA_2 = \[\n(.*?)\n\];$", HTML, re.M | re.S).group(1).split("\n")]
UNITS += ADDED
SIZE = int(re.search(r"const LESSON_SIZE=(\d+)", HTML).group(1))


class Lessons(unittest.TestCase):
    def test_length(self):
        for unit in UNITS:
            for lesson in unit["lessons"]:
                own = [q for q in lesson["questions"] if not q.get("extra")]
                lend = [q for other in unit["lessons"] if other is not lesson for q in other["questions"]
                        if not q.get("follows") and (q.get("type") or q.get("options"))]
                self.assertLessEqual(len(own), SIZE, f"{lesson['id']}: mark some questions as extra")
                self.assertGreaterEqual(len(own) + len(lend), SIZE, f"{lesson['id']}: too few questions in this unit")
                if len(own) < len(lesson["questions"]):
                    self.assertEqual(len(own), SIZE, f"{lesson['id']}: extra questions left out of a short lesson")

    def test_questions_that_follow_keep_the_one_before(self):
        for unit in UNITS:
            for lesson in unit["lessons"]:
                qs = lesson["questions"]
                for before, q in zip([None] + qs, qs):
                    if q.get("follows"):
                        self.assertIsNotNone(before, q["id"])
                        self.assertTrue(q.get("extra") or not before.get("extra"), q["id"])

    def test_explanations_never_point_at_a_position(self):
        """The app shuffles the answers, so "the first case" would point at the wrong one."""
        where = re.compile(r"\b(?:the (?:first|second|third|fourth|last|top|bottom) (?:one|two|three|case|option|answer|choice)s?"
                           r"|(?:option|answer|choice) [A-D1-4])\b", re.I)
        for q in (q for unit in UNITS for lesson in unit["lessons"] for q in lesson["questions"]):
            found = where.search(f"{q.get('exp') or ''} {q.get('hint') or ''}")
            if q["id"] != "UA1-2.3":  # "the first two" there means the formula it has just written out
                self.assertIsNone(found, f"{q['id']}: {found and found.group()}")

    def test_questions_are_valid(self):
        seen = set()
        for unit in UNITS:
            for lesson in unit["lessons"]:
                for q in lesson["questions"]:
                    with self.subTest(q["id"]):
                        self.assertNotIn(q["id"], seen)
                        seen.add(q["id"])
                        self.assertTrue(q["step"] and q["q"] and q["exp"])
                        kind = q.get("type")
                        if kind is None and q.get("options"):
                            self.assertEqual(len(set(q["options"])), 4)
                            self.assertIn(q["answer"], range(4))
                        elif kind == "tf":
                            self.assertIsInstance(q["answer"], bool)
                        elif kind == "fill":
                            self.assertEqual(q["text"].count("___"), len(q["answer"]))
                            self.assertEqual(len(set(q["bank"])), len(q["bank"]))
                            self.assertLessEqual(set(q["answer"]), set(q["bank"]))
                            self.assertIn(len(q["bank"]) - len(q["answer"]), (2, 3))
                        elif kind == "match":
                            self.assertIn(len(q["pairs"]), (3, 4))
                            for side in zip(*q["pairs"]):
                                self.assertEqual(len(set(side)), len(side))
                        elif kind == "order":
                            self.assertIn(len(set(q["items"])), (3, 4, 5))
                        elif kind == "sort":
                            self.assertIn(len(q["buckets"]), (2, 3))
                            self.assertLessEqual(len(q["items"]), 6)
                            self.assertEqual({i[1] for i in q["items"]}, set(range(len(q["buckets"]))))
                        else:
                            self.assertIsNone(kind)   # "Say it out loud"

    def test_the_right_option_cannot_be_guessed_by_its_length(self):
        # With four options, pure chance is 25%. Above about 30% people can pick the longest (or shortest) without reading
        tracks = {}
        for unit in UNITS:
            for lesson in unit["lessons"]:
                for q in lesson["questions"]:
                    if q.get("options"):
                        sizes = [len(o) for o in q["options"]]
                        right = sizes.pop(q["answer"])
                        tracks.setdefault(unit["track"], []).append((right > max(sizes), right < min(sizes)))
        for track, rows in tracks.items():
            for i, word in enumerate(("longest", "shortest")):
                share = sum(r[i] for r in rows) / len(rows)
                with self.subTest(track=track, word=word):
                    self.assertLessEqual(share, .30, f"{track}: the right option is the {word} in {share:.0%} of questions")

    def test_private_equity_and_sales_trading(self):
        network = (DOCS / "network.html").read_text(encoding="utf-8")
        titles = json.loads(re.search(r"^const LESSONS = (\{.*?\});?$", network, re.M).group(1))
        settings = (DOCS / "settings.html").read_text(encoding="utf-8")
        for track, name, lessons in (("pe", "Private Equity", 15), ("st", "Sales & Trading", 18)):
            for page in (HTML, settings, network):
                self.assertRegex(page, rf'\b{track}: ?(\{{name:)?"{name}"')
            mine = [u for u in UNITS if u["track"] == track]
            self.assertEqual({u["level"] for u in mine}, {"intern", "analyst", "partner"})
            self.assertEqual(sum(len(u["lessons"]) for u in mine), lessons)
            for unit in mine:
                for lesson in unit["lessons"]:
                    self.assertEqual(len(lesson["questions"]), SIZE, lesson["id"])
                    self.assertRegex(HTML, rf'(?m)^{lesson["id"]}:"', "needs a line in GUIDE")
                    self.assertEqual(titles.get(lesson["id"]), {"t": lesson["title"], "u": unit["title"]})
                    for q in lesson["questions"]:
                        self.assertRegex(q["source"]["url"], r"^https://[\w.-]+/", q["id"])
                        self.assertTrue(q["source"]["fact"], q["id"])

    def test_added_units_are_complete(self):
        """Each has 3 lessons of its own questions, a key idea, a title for Network and a source behind every answer."""
        network = (DOCS / "network.html").read_text(encoding="utf-8")
        titles = json.loads(re.search(r"^const LESSONS = (\{.*?\});?$", network, re.M).group(1))
        self.assertIn("DATA.push(...DATA_2);", HTML)
        self.assertEqual(len({u["unit"] for u in UNITS}), len(UNITS))
        for unit in ADDED:
            self.assertEqual(len(unit["lessons"]), 3, unit["unit"])
            choices = [q for lesson in unit["lessons"] for q in lesson["questions"] if q.get("options")]
            longest = [q["id"] for q in choices if all(len(q["options"][q["answer"]]) > len(o)
                       for i, o in enumerate(q["options"]) if i != q["answer"])]
            self.assertLessEqual(len(longest) / len(choices), .3, f"the right answer is the longest too often: {longest}")
            for n, lesson in enumerate(unit["lessons"], 1):
                self.assertEqual(lesson["id"], f"u{unit['unit']}l{n}")
                self.assertRegex(lesson["id"], r"^u[A-Z0-9]{1,6}l[0-9]{1,2}$")
                self.assertEqual(len(lesson["questions"]), SIZE, lesson["id"])
                self.assertRegex(HTML, rf'(?m)^{lesson["id"]}:"', "needs a line in GUIDE")
                self.assertEqual(titles.get(lesson["id"]), {"t": lesson["title"], "u": unit["title"]})
                for q in lesson["questions"]:
                    self.assertRegex(q["source"]["url"], r"^https://[\w.-]+/", q["id"])
                    self.assertTrue(q["source"]["fact"], q["id"])

    def test_shared_units_name_real_tracks(self):
        tracks = {u["track"] for u in UNITS}
        for unit in UNITS:
            self.assertLessEqual(set(unit.get("also", [])), tracks - {"core", unit["track"]}, unit["unit"])

    def test_no_daily_goal_to_pick(self):
        for name in ["learn", "settings", "privacy", "terms"]:
            text = (Path(__file__).resolve().parent.parent / "docs" / f"{name}.html").read_text(encoding="utf-8")
            self.assertNotRegex(text, r"(?i)daily\s+goal", name)


if __name__ == "__main__":
    unittest.main()
