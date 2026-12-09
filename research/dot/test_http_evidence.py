from datetime import datetime, timezone
from email.message import Message
from io import BytesIO
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError

import probe

class Response(BytesIO):
    def __init__(self, value):
        super().__init__(value)
        self.status = 200
        self.headers = Message()

class EvidenceTests(TestCase):
    def error(self, code, body, retry=None):
        h = Message()
        if retry is not None:
            h["Retry-After"] = retry
        e = HTTPError(probe.KILO_CHAT, code, "test error", h, BytesIO(body))
        with patch("urllib.request.OpenerDirector.open", side_effect=e):
            return probe.request(probe.KILO_CHAT)

    def test_html_429(self):
        actual, body = self.error(429, b"<html>busy</html>", "60")
        self.assertEqual((actual["http"], actual["retry_after_s"], actual["body_state"]),
                         (429, 60, "invalid_json"))
        self.assertEqual(body, {})

    def test_empty_402(self):
        actual, body = self.error(402, b"")
        self.assertEqual((actual["http"], actual["retry_after_s"], actual["body_state"]),
                         (402, None, "empty"))
        self.assertEqual(body, {})

    def test_invalid_200_remains_unverified(self):
        with patch("urllib.request.OpenerDirector.open", return_value=Response(b"{invalid")):
            actual, body = probe.request(probe.KILO_CHAT)
        self.assertEqual((actual["http"], actual["body_state"], body), (200, "invalid_json", {}))

    def test_retry_http_date(self):
        now = datetime(2026, 12, 7, 17, tzinfo=timezone.utc)
        self.assertEqual(probe.retry_after_seconds("Mon, 07 Dec 2026 17:01:00 GMT", now), 60)
        self.assertEqual(probe.retry_after_seconds("Mon, 07 Dec 2026 16:59:50 GMT", now), 0)
        self.assertIsNone(probe.retry_after_seconds("-1", now))
        self.assertIsNone(probe.retry_after_seconds("9000000000000000000000", now))

    def test_over_limit(self):
        with patch("urllib.request.OpenerDirector.open", return_value=Response(b" " * 4_000_001)):
            actual, body = probe.request(probe.KILO_CHAT)
        self.assertEqual((actual["http"], actual["body_state"], body), (200, "over_limit", {}))

    def test_malformed_catalog_not_zero_rows(self):
        with patch("urllib.request.OpenerDirector.open", return_value=Response(b"{invalid")):
            actual, rows = probe.catalog("kilo")
        self.assertEqual((actual["http"], actual["body_state"], rows), (200, "invalid_json", []))
        self.assertNotIn("row_count", actual)
