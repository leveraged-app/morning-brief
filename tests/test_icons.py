"""Checks that the only emoji in the app are the four cheers on the Feed. Icons come from its own line-icon set.

Run with: python -m unittest discover tests
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Pictures, dingbats such as ticks and stars, and the invisible mark that turns a plain symbol into an emoji
EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F]|&#x?(?:1F[0-9A-F]{3}|12[789]\\d{3});|\\\\u\\{?1F|\\\\uD83[C-E]", re.I)


CHEERS = ["🔥", "👏", "🐂", "💯"]
CHEER_LINE = re.compile(r"^const RX = \{fire: .*\};$", re.M)


class NoEmoji(unittest.TestCase):
    def test_the_cheers_are_exactly_the_four(self):
        lines = CHEER_LINE.findall((ROOT / "docs/network.html").read_text(encoding="utf-8"))
        self.assertEqual([EMOJI.findall(x) for x in lines], [CHEERS])

    def test_pages_and_emails(self):
        files = [ROOT / "brief.py", *(ROOT / "docs").glob("*.html"), *(ROOT / "docs/assets").glob("*.*"), *(ROOT / "emails").glob("*.html")]
        for f in files:
            if f.suffix in (".py", ".html", ".css", ".js"):
                with self.subTest(f.name):
                    text = f.read_text(encoding="utf-8")
                    if f.name == "network.html":
                        text = CHEER_LINE.sub("", text, count=1)
                    self.assertEqual(EMOJI.findall(text), [])


if __name__ == "__main__":
    unittest.main()
