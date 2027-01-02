"""Answers a matching question in a real browser, by touch and by keyboard. Nothing leaves this computer: outside addresses are blocked.
Needs Node and Playwright. Skipped, with a message, where they aren't installed."""
import functools
import http.server
import json
import shutil
import subprocess
import threading
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
DOCS = HERE.parent / "docs"
READY = bool(shutil.which("node")) and subprocess.run(
    ["node", "-e", "require('playwright')"], capture_output=True).returncode == 0


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@unittest.skipUnless(READY, "Node and Playwright are needed to try the matching question")
class Match(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(DOCS)))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        run = subprocess.run(["node", str(HERE / "match.js"), f"http://127.0.0.1:{cls.server.server_port}"],
                             capture_output=True, text=True, timeout=180)
        try:
            cls.results = json.loads(run.stdout)
        except ValueError:
            cls.results = {"the browser started": run.stderr[-800:] or "no answer"}

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_match(self):
        self.assertGreaterEqual(len(self.results), 1)
        for name, problem in self.results.items():
            with self.subTest(name):
                self.assertEqual(problem, "")


if __name__ == "__main__":
    unittest.main()
