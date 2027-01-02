"""The database files and the pages agree on which functions the app calls and which lessons can pay XP."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SQL, DOCS = ROOT / "sql", ROOT / "docs"


def app_list(name):
    text = (SQL / name).read_text(encoding="utf-8")
    return re.findall(r"'(\w+)'", re.search(r"array\[('award_xp','league_week'.*?)\]", text, re.S).group(1))


class Sql(unittest.TestCase):
    def test_every_function_the_pages_call_is_listed(self):
        text = "\n".join(p.read_text(encoding="utf-8") for p in [*DOCS.glob("*.html"), *DOCS.glob("assets/*.js"), ROOT / "brief.py"])
        called = set(re.findall(r"""\b(?:rpc|keep)\(["'](\w+)["']""", text)) | set(re.findall(r"rest/v1/rpc/(\w+)", text))
        called |= {"profile_look", "start_friend_streak", "end_friend_streak"}   # called through a variable or a helper
        called -= {"resolve_market_calls"}   # only the daily job, with the service key
        listed = app_list("07_xp_limits_and_helpers.sql")
        self.assertGreater(len(called), 15)
        self.assertEqual(called - set(listed), set())
        self.assertEqual(listed, app_list("02_security_audit.sql"))

    def test_every_lesson_can_pay_xp(self):
        rule = re.search(r"p_source !~ '([^']+)'", (SQL / "07_xp_limits_and_helpers.sql").read_text(encoding="utf-8")).group(1)
        ids = re.findall(r'"id": "([^"]+)", "title"', (DOCS / "learn.html").read_text(encoding="utf-8"))
        self.assertGreater(len(ids), 100)
        for lesson in ids:
            self.assertRegex(lesson, rule)

    def test_the_audit_only_reads(self):
        text = re.sub(r"--.*|'[^']*'", "", (SQL / "02_security_audit.sql").read_text(encoding="utf-8"))
        self.assertNotRegex(text, r"(?i)\b(insert|update|delete|create|alter|drop|grant|revoke|do)\b")


if __name__ == "__main__":
    unittest.main()
