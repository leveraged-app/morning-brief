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

    def test_welcome_shows_without_scripts(self):
        text = self.html("start")
        frame = text.split('<section id="welcome"')[1].split("</section>")[0]
        self.assertNotIn("hidden", frame.replace('aria-hidden="true"', "").split("<h1")[0])
        for part in ['class="scr on"', "S&amp;P 500", 'class="w-cap">A 5-minute', "Get started"]:
            self.assertIn(part, frame)
        # Safari before 26.1 gives a height of 100% no height here, which left an empty box on iPhones
        for rule in re.findall(r"\.(?:w-card|w-row)[^{}]*\{[^}]*\}", text):
            self.assertNotIn("height:100%", rule)
        self.assertIn(".w-card,.w-row{position:absolute;inset:0}", text)


    def test_welcome_only_moves_what_is_cheap(self):
        """Motion on Welcome and in the logo intro is transform and opacity only, so it stays smooth on phones."""
        text = self.html("start")
        css = text.split("#welcome{display:flex")[1].split("/* ---- the set-up questions")[0]
        for value in re.findall(r"transition:([^;}]+)", css):
            for part in re.sub(r"\([^)]*\)", "", value.replace("!important", "")).split(","):
                self.assertIn(part.split()[0], {"transform", "opacity", "none"}, value)
        script = text.split("const STILL")[1].split("// ---------- Log in, and Create account")[0]
        self.assertNotIn("setInterval", script)
        for frames in re.findall(r"\.animate\(\[(.*?)\],", text.split("function intro()")[1].split("async function boot")[0]):
            self.assertLessEqual(set(re.findall(r"(\w+):", frames)), {"transform", "opacity"})


    def test_setup_never_answers_for_people(self):
        """Nothing is ticked before a tap. test_tour.py plays set-up through and checks that no lesson opens by itself."""
        text = self.html("start")
        self.assertIn('aim: kept.aim || d.aim || ""', text)
        self.assertIn('level: kept.level || d.level || ""', text)

    def test_schools(self):
        """The file tools/build_schools.py makes: no repeats, and every name fits the database's rule"""
        import json
        data = json.loads((DOCS / "assets/schools.json").read_text(encoding="utf-8"))
        rows = data["top"] + data["list"]
        names = [r[0] for r in rows]
        self.assertGreater(len(names), 4000)
        self.assertEqual(len(names), len(set(names)))
        for row in rows:
            self.assertRegex(row[0], r"^[^<>]{2,80}$")
            self.assertLess(row[1], len(data["places"]))
        for name in ["Wilfrid Laurier (Lazaridis)", "Simon Fraser University", "Seneca College", "Harvard University"]:
            self.assertIn(name, names)

    def test_welcome_never_stands_still(self):
        """Jack's rule: nothing on Welcome waits longer than about 1.5 seconds, counting from the last step of each part"""
        script = self.html("start").split("const STILL")[1].split("// ---------- Log in, and Create account")[0]
        part = int(re.search(r"PART_MS = (\d+)", script).group(1))
        for steps in re.findall(r"steps: \[([\d, ]+)\]", script):
            at = [0] + [int(x) for x in steps.split(",")]
            self.assertLessEqual(max(b - a for a, b in zip(at, at[1:])), 1500)
            self.assertLessEqual(part - at[-1] - 500, 1500)   # a step moves for half a second

    def test_tour_points_at_real_tabs(self):
        text = (DOCS / "assets/tour.js").read_text()
        self.assertIn('ORDER=["index","network","archive","learn"]', text)
        hops = re.findall(r'tab\("(\w+)"', text)
        self.assertEqual(hops, ["network", "archive", "learn", "learn"])
        for name in hops:
            self.assertRegex(self.html("settings"), rf'<a href="{name}\.html">.*</svg>{name.title()}</a>')

    def test_tour_sentences(self):
        """Every step says what it is in one plain sentence"""
        said = re.findall(r'(?:p:|tab\("\w+",)"([^"]+)"', (DOCS / "assets/tour.js").read_text())
        self.assertGreaterEqual(len(said), 18)
        for line in said:
            self.assertRegex(line, r"^[A-Z][^.!]*\.$")


    def test_every_page_asks_for_the_same_shared_files(self):
        """Old and new versions of the shared files must never mix. After a change: python brief.py --rebuild-site, and commit docs/."""
        for page in sorted(DOCS.rglob("*.html")):
            versions = set(re.findall(r"assets/\w+\.(?:js|css)\?v=(\w+)", page.read_text(encoding="utf-8")))
            self.assertEqual(versions, {brief.ASSETS_VERSION}, page.relative_to(DOCS))


if __name__ == "__main__":
    unittest.main()
