import json
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from research_view import latest, valid_link

class ResearchViewTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.path=self.root/"research-reports"/"latest.json"
        self.path.parent.mkdir()
        self.now=datetime(2026,12,7,21,tzinfo=timezone.utc)
        self.report={"generated_at":self.now.isoformat(),"status":"ok","archive_count":137,"new_count":11,
            "retrieved_count":82,"source_health":[{"source":"arxiv","status":"ok"}],
            "items":[{"id":"arxiv:2612.07500","title":"Fixture","date":"2026-12-07","kind":"preprint",
                      "topic":"Agent orchestration","evidence_status":"Metadata only",
                      "source_links":[{"source":"arxiv","url":"https://arxiv.org/abs/2612.07500"}]}]}
    def save(self):
        self.path.write_text(json.dumps(self.report))
    def test_missing_and_invalid_report(self):
        self.assertFalse(latest(self.root,self.now)["available"])
        self.path.write_text("{")
        self.assertFalse(latest(self.root,self.now)["available"])
    def test_public_source_only(self):
        for url in ("javascript:alert(1)","https://arxiv.org.evil.test/","https://arxiv.org@evil.test/","http://arxiv.org/","https://arxiv.org:8080/","https://arxiv.org/\n"):
            self.assertFalse(valid_link({"source":"arxiv","url":url}))
        self.assertTrue(valid_link({"source":"arxiv","url":"https://arxiv.org/abs/2612.07500"}))
        self.report["items"][0]["source_links"].append({"source":"arxiv","url":"https://evil.test"})
        self.save()
        self.assertEqual(len(latest(self.root,self.now)["items"][0]["source_links"]),1)
    def test_report_freshness(self):
        self.save()
        self.assertFalse(latest(self.root,self.now)["stale"])
        self.assertTrue(latest(self.root,self.now+timedelta(days=2))["stale"])
        self.assertFalse(latest(self.root,self.now-timedelta(hours=1))["available"])
    def test_invalid_counts(self):
        self.report["archive_count"]=True
        self.save()
        self.assertFalse(latest(self.root,self.now)["available"])
