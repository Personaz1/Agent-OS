import json
from unittest import TestCase
from unittest.mock import patch

import tool_roundtrip as t

VALID = {"type":"function", "id":"call_demo",
         "function":{"name":t.TOOL,"arguments":'{"a":17,"b":29}'}}

def response(msg,reason="tool_calls",cost=None):
    return {"choices":[{"message":msg,"finish_reason":reason}],"usage":{"cost":cost}}

class RoundtripTests(TestCase):
    def test_strict_schema(self):
        for bad in (
          '{"a":17,"a":17,"b":29}', '{"a":17.0,"b":29}', '{"a":"17","b":29}',
          '{"a":true,"b":29}', '{"a":17,"b":29,"extra":0}', '{"a":29,"b":17}',
          '{"a":17}', 'not json',
        ):
            call = VALID | {"function":VALID["function"] | {"arguments":bad}}
            self.assertIsNone(t.validate_call({"tool_calls":[call]}))
        for call in (VALID|{"id":"unsafe\n"},VALID|{"function":VALID["function"]|{"name":"external"}}):
            self.assertIsNone(t.validate_call({"tool_calls":[call]}))
        self.assertIsNone(t.validate_call({"tool_calls":[VALID,VALID]}))

    def test_model_precheck_no_http(self):
        with patch.object(t.probe,"request") as req:
            with self.assertRaises(ValueError):
                t.roundtrip("kilo","org/paid","demo")
            req.assert_not_called()

    def test_catalog_gate_no_http_chat(self):
        with patch.object(t,"eligible",return_value=({"http":200},False)), patch.object(t.probe,"request") as req:
            self.assertEqual(t.roundtrip("kilo","org/zero:free","demo")["status"],"skipped_catalog_gate")
            req.assert_not_called()

    def test_rate_limit_does_not_retry(self):
        with patch.object(t,"eligible",return_value=({"http":200},True)), patch.object(
            t.probe,"request",return_value=({"http":429,"retry_after_s":60},{})) as req:
            d=t.roundtrip("kilo","org/zero:free","demo")
            self.assertEqual(d["step1"]["retry_after_s"],60)
            self.assertNotIn("step2",d)
            self.assertEqual(req.call_count,1)

    def test_same_id_and_private_random_receipt(self):
        with patch.object(t,"eligible",return_value=({"http":200},True)), patch.object(
            t.probe,"request",side_effect=[
                ({"http":200},response({"tool_calls":[VALID]},cost=0)),
                ({"http":200},response({"content":"RECEIPT-46-demo"},"stop",0)),
            ]) as req:
            d=t.roundtrip("kilo","org/zero:free","demo")
            self.assertEqual(d["status"],"roundtrip_verified")
            first=req.call_args_list[0].args[1]
            second=req.call_args_list[1].args[1]
            self.assertNotIn("demo",json.dumps(first))
            self.assertEqual(second["messages"][-1]["tool_call_id"],"call_demo")
            self.assertEqual(second["tool_choice"],"none")
            self.assertNotIn("RECEIPT-46-demo",json.dumps(d))

    def test_pollinations_wait_and_mismatch(self):
        with patch.object(t,"eligible",return_value=({"http":200},True)), patch.object(t.time,"sleep") as pause, patch.object(
            t.probe,"request",side_effect=[
                ({"http":200},response({"tool_calls":[VALID]})),
                ({"http":200},response({"content":"wrong"},"stop")),
            ]):
            d=t.roundtrip("pollinations_classic","openai-fast","demo")
            pause.assert_called_once_with(46)
            self.assertEqual(d["status"],"second_turn_unverified")

    def test_registry_evidence_never_enables_route(self):
        import build_registry
        providers = {row["id"]: row for row in build_registry.registry()["providers"]}
        self.assertFalse(providers["kilo"]["enabled_by_default"])
        self.assertFalse(providers["pollinations_classic"]["enabled_by_default"])
        self.assertEqual(providers["kilo"]["tool_roundtrip_evidence"][0]["model"],
                         "nvidia/nemotron-3.5-lightning:free")
        self.assertEqual(providers["kilo"]["tool_roundtrip_evidence"][0]["status"],
                         "roundtrip_verified")
