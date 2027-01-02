"""Every lesson in Learn is the same length. learn.html fills short ones from their own unit, so the unit must have enough to lend."""
import json
import re
import unittest
from pathlib import Path

HTML = (Path(__file__).resolve().parent.parent / "docs" / "learn.html").read_text(encoding="utf-8")
UNITS = json.loads(re.search(r"^const DATA = (.*?);?$", HTML, re.M).group(1))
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

    def test_no_daily_goal_to_pick(self):
        for name in ["learn", "settings", "privacy", "terms"]:
            text = (Path(__file__).resolve().parent.parent / "docs" / f"{name}.html").read_text(encoding="utf-8")
            self.assertNotRegex(text, r"(?i)daily\s+goal", name)


if __name__ == "__main__":
    unittest.main()
