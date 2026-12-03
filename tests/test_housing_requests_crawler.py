"""Focused checks for access blocks and transient server responses."""

import contextlib
import csv
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "collection"))

from housing_requests_crawler import AccessBlocked, fetch_html, main, parse_args


class FakeResponse:
    def __init__(self, status_code, text):
        self.status_code = status_code
        self.text = text


class FakeSession:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.calls = 0

    def get(self, url, timeout):
        self.calls += 1
        return next(self.responses)


class FetchHtmlTests(unittest.TestCase):
    def test_challenge_page_with_http_200_is_blocked(self):
        session = FakeSession([FakeResponse(200, "<title>Just a moment...</title>")])
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(AccessBlocked):
                fetch_html(session, "https://example.test/p1", 10, 2, Path(directory), {"errors": []})
        self.assertEqual(session.calls, 1)

    def test_403_is_not_retried(self):
        session = FakeSession([FakeResponse(403, "blocked")])
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(AccessBlocked):
                fetch_html(session, "https://example.test/p1", 10, 2, Path(directory), {"errors": []})
        self.assertEqual(session.calls, 1)

    def test_transient_503_is_retried(self):
        session = FakeSession([FakeResponse(503, "unavailable"), FakeResponse(200, "<html>ok</html>")])
        log = {"errors": []}
        with tempfile.TemporaryDirectory() as directory, patch("housing_requests_crawler.time.sleep") as sleep:
            html, status, _ = fetch_html(session, "https://example.test/p1", 10, 2, Path(directory), log)
        self.assertEqual((html, status, session.calls), ("<html>ok</html>", 200, 2))
        self.assertEqual(len(log["errors"]), 1)
        sleep.assert_called_once_with(2)

    def test_configured_crawl_saves_pages_and_resumes_with_saved_settings(self):
        def listing(number):
            return (
                f'<a data-product-id="{number}" href="/ban-can-ho-chung-cu-ha-noi/test-pr{number}">'
                '<div class="re__card-title">Test apartment</div>'
                '<span class="re__card-config-price">2 tỷ</span>'
                '<span class="re__card-config-area">50 m²</span></a>'
            )

        robots = FakeResponse(200, "User-agent: *\nDisallow:\n")
        first_session = FakeSession([
            robots, FakeResponse(200, listing(101) + '<a class="re__pagination-number">2</a>'),
        ])
        resumed_session = FakeSession([robots, FakeResponse(200, listing(101) + listing(102))])
        config_path = Path(__file__).resolve().parents[1] / "config" / "housing_requests.json"
        digest = hashlib.sha256(config_path.read_bytes()).hexdigest()
        with tempfile.TemporaryDirectory() as directory, \
             patch("housing_requests_crawler.session_for_site", side_effect=[
                 contextlib.nullcontext(first_session), contextlib.nullcontext(resumed_session),
             ]), patch("housing_requests_crawler.time.sleep") as sleep:
            self.assertEqual(main(["--config", str(config_path), "--max-pages", "1",
                                   "--output-root", directory]), 0)
            run_dir = next(Path(directory).iterdir())
            log_path = run_dir / "collection_log.json"
            first = json.loads(log_path.read_text(encoding="utf-8"))
            self.assertEqual((first["status"], first["end_page"]), ("partial", 2))
            self.assertEqual(first["configuration"]["sha256"], digest)
            self.assertEqual(first["invocations"][0]["max_pages"], 1)
            self.assertEqual(main(["--resume", str(run_dir)]), 0)
            log = json.loads(log_path.read_text(encoding="utf-8"))
            with (run_dir / "housing_raw.csv").open(encoding="utf-8-sig", newline="") as handle:
                ids = [row["listing_id"] for row in csv.DictReader(handle)]
            self.assertEqual(ids, ["101", "102"])
            self.assertEqual([entry["number"] for entry in log["pages"]], [1, 2])
            self.assertEqual(log["status"], "complete")
            self.assertEqual(log["invocations"][1]["timeout_seconds"], 30)
            self.assertEqual([args.args[0] for args in sleep.call_args_list], [8, 8])
            self.assertEqual(resumed_session.calls, 2)

    def test_invalid_config_is_rejected_before_starting(self):
        with tempfile.TemporaryDirectory() as directory, \
             contextlib.redirect_stderr(io.StringIO()) as stderr:
            config_path = Path(directory) / "invalid.json"
            config_path.write_text('{"timeout": true}', encoding="utf-8")
            with self.assertRaises(SystemExit) as error:
                parse_args(["--config", str(config_path)])
            self.assertEqual(error.exception.code, 2)
            self.assertIn("Invalid type for crawler config option: timeout", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
