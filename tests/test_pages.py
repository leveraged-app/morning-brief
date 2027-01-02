"""Who can open what: the sign-up gate is on every app page, and never on Terms, Privacy or the sign-in page itself."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import brief  # noqa: E402

DOCS = ROOT / "docs"
HAND = ["learn", "network", "settings", "start", "terms", "privacy"]


class Pages(unittest.TestCase):
    def html(self, name):
        return (DOCS / f"{name}.html").read_text(encoding="utf-8")

    def test_gate_runs_before_the_page_draws(self):
        pages = {n: self.html(n) for n in ["learn", "network", "settings"]}
        pages["today"] = brief.page("Today", "", "", "today")
        pages["day"] = brief.page("Day", "", "../", "archive")
        for name, text in pages.items():
            head = text.split("</head>")[0]
            self.assertRegex(head, r'ui\.js\?v=\w+"></script>\s*<script src="(\.\./)?assets/gate\.js\?v=', name)

    def test_terms_and_privacy_stay_open(self):
        for name in ["terms", "privacy"]:
            self.assertNotIn("gate.js", self.html(name), name)

    def test_one_version_of_the_shared_files(self):
        for name in HAND:
            found = set(re.findall(r'assets/\w+\.(?:js|css)\?v=(\w+)', self.html(name)))
            self.assertEqual(found, {brief.ASSETS_VERSION}, name)

    def test_terms_date_matches_what_people_accept(self):
        import datetime
        day = datetime.date.fromisoformat(re.search(r'const TERMS = "([\d-]+)"', self.html("start")).group(1))
        self.assertIn(f"Effective {day:%B} {day.day}, {day.year}", self.html("terms"))


if __name__ == "__main__":
    unittest.main()
