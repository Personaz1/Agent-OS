import unittest
from unittest.mock import patch
from urllib.parse import urlsplit
import build_registry as build
import probe

class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.data = build.registry()
        self.rows = {x["id"]: x for x in self.data["providers"]}

    def test_unique_and_valid_sources(self):
        self.assertEqual(len(self.rows), len(self.data["providers"]))
        for row in self.rows.values():
            self.assertTrue(row["sources"])
            self.assertTrue(all(urlsplit(url).scheme == "https" for url in row["sources"]))
            self.assertIn(row["class"], build.CLASSES)
            self.assertTrue(row["billing_constraint"])

    def test_fail_closed(self):
        self.assertEqual(self.data["default_policy"]["max_usd"], 0)
        self.assertFalse(self.data["default_policy"]["allow_paid_fallback"])
        self.assertFalse(self.data["default_policy"]["fallback_after_stream_or_side_effect"])
        self.assertTrue(all(not r["enabled_by_default"] for r in self.data["providers"]))
        self.assertTrue(all(not r["enabled_by_default"] for r in self.data["runtimes"]))

    def test_not_external_fallbacks(self):
        for name in ("mistral", "opencode_zen", "cerebras", "github_models",
                     "huggingface", "ollama_cloud", "siliconflow_cn"):
            self.assertFalse(self.rows[name]["would_consider_fallback_after_verification"])
        self.assertTrue(next(x for x in self.data["runtimes"] if x["id"] == "codex")["invocation_forbidden"])

    def test_local_only_loopback(self):
        for row in self.rows.values():
            if row["class"] == "local":
                self.assertEqual(urlsplit(row["endpoint"]).hostname, "127.0.0.1")

class ProbeTests(unittest.TestCase):
    def test_fail_closed_on_drift(self):
        for row in ({}, {"id": probe.MODEL, "isFree": True},
                    {"id": probe.MODEL, "isFree": False, "pricing": {"prompt":"0","completion":"0"}},
                    {"id": probe.MODEL, "isFree": True, "pricing": {"prompt":"0","completion":"0.001"}}):
            with patch.object(probe, "request") as req:
                self.assertEqual(probe.completion([row] if row else [])["outcome"],
                                 "skipped_no_current_zero_price_attestation")
                req.assert_not_called()

    def test_no_unknown_hosts(self):
        with self.assertRaises(ValueError):
            probe.request("https://example.com")

    def test_response_requires_proof(self):
        live_candidate = {"id": probe.MODEL, "isFree": True, "pricing": {"prompt":"0","completion":"0"}}
        with patch.object(probe, "request", return_value=(
                {"http": 200}, {"choices":[{"message":{"content":"PONG"}}], "usage":{"cost":0}})):
            self.assertEqual(probe.completion([live_candidate])["outcome"], "passed")
        with patch.object(probe, "request", return_value=(
                {"http": 200}, {"choices":[{"message":{"content":"PONG"}}]})):
            self.assertEqual(probe.completion([live_candidate])["outcome"], "not_verified")

if __name__ == "__main__":
    unittest.main()
