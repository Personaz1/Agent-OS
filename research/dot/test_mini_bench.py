from unittest import TestCase
from unittest.mock import patch
import mini_bench as m

ELIGIBLE = {"id":m.MODEL,"isFree":True,"pricing":{"prompt":"0","completion":"0"}}
CATALOG = {"http":200,"checked_at":"2026-12-07T00:00:00+00:00"}

class MiniBenchTests(TestCase):
    def test_scoring_rejects_near_misses(self):
        for raw in ('{"x":true}', '{"x":1.0}', '{"x":1,"extra":null}', '{"not_x":1}'):
            self.assertEqual(m.score(raw,{"x":1}),"wrong_value_or_type")
        for raw in ('{"x":1,"x":1}', '```json\n{"x":1}\n```', '{} trailing'):
            self.assertEqual(m.score(raw,{"x":1}),"not_strict_json")
        self.assertEqual(m.score(' {"x":1} ',{"x":1}),"pass")

    def test_no_post_without_attestation(self):
        with patch.object(m.probe,"catalog",return_value=(CATALOG,[])), patch.object(m.probe,"request") as req:
            d=m.run()
            self.assertEqual(d["attempted"],0)
            req.assert_not_called()

    def test_stops_on_429_no_retry_or_fallback(self):
        with patch.object(m.probe,"catalog",return_value=(CATALOG,[ELIGIBLE])), patch.object(
            m.probe,"request",return_value=({"http":429,"elapsed_ms":500,"retry_after_s":1},{})) as req:
            d=m.run()
            self.assertEqual(d["passed"],0)
            self.assertEqual(d["cases"][0]["retry_after_s"],1)
            req.assert_called_once()

    def test_zero_cost_required_to_continue(self):
        with patch.object(m.probe,"catalog",return_value=(CATALOG,[ELIGIBLE])), patch.object(
            m.probe,"request",return_value=({"http":200,"elapsed_ms":500},{})) as req:
            d=m.run()
            self.assertEqual(d["stop_reason"],"no_zero_cost_report")
            self.assertEqual(d["passed"],0)
            req.assert_called_once()
