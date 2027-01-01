"""Checks that no emoji is used anywhere in the app. Icons come from its own line-icon set.

Run with: python -m unittest discover tests
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Pictures, dingbats such as ticks and stars, and the invisible mark that turns a plain symbol into an emoji
EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F]|&#x?(?:1F[0-9A-F]{3}|12[789]\\d{3});|\\\\u\\{?1F|\\\\uD83[C-E]", re.I)


class NoEmoji(unittest.TestCase):
    def test_pages_and_emails(self):
        files = [ROOT / "brief.py", *(ROOT / "docs").glob("*.html"), *(ROOT / "docs/assets").glob("*.*"), *(ROOT / "emails").glob("*.html")]
        for f in files:
            if f.suffix in (".py", ".html", ".css", ".js"):
                with self.subTest(f.name):
                    self.assertEqual(EMOJI.findall(f.read_text(encoding="utf-8")), [])


if __name__ == "__main__":
    unittest.main()
