from unittest import TestCase
from unittest.mock import patch
from free_compute import public_probe as q, model_matrix as m, quota_policy as p

class FreeTests(TestCase):
    def test_strict_host_rejects_nonapproved(self):
        for url in ("http://example.org","https://api.llm7.io/v1/chat/completions"):
            with self.assertRaises(ValueError):
                q.http(url,{"model":"test"})

    def test_unknown_price_absence_is_not_zero(self):
        self.assertFalse(q.gate("ovhcloud",{"pricing":{"prompt":"0"}}))
        self.assertFalse(q.gate("ovhcloud",{"pricing":{"prompt":"0","completion":"0","web_search":".01"}}))
        self.assertTrue(q.gate("ovhcloud",{"pricing":{"prompt":"0.000","completion":0,"currency_unit":"USD"}}))
        self.assertFalse(q.is_zero(True))

    def test_drift_no_inference_no_auto_enable(self):
        def snap(models):
            return {"catalogs":{"kilo":{"free_candidates":models}}}
        x=m.diff(snap({"A":1,"B":2}),snap({"B":3,"C":4}))
        self.assertEqual(len(x),3)
        self.assertTrue(all(not y["auto_enable"] for y in x))
        self.assertEqual(m.diff(snap({"A":1}),snap(None))[0]["kind"],"unverified_catalog")

    def test_endpoint_price_diff_ignores_latency(self):
        def ep(price,speed):
            return {"catalogs":{},"openrouter_endpoint_samples":{
              "route":{"catalog_complete_for_request":True,"endpoints":[{"pricing_raw_units_provider":{"prompt":price},
                                                  "last_30m_latency_vendor_metadata":speed}]}}}
        self.assertEqual(m.diff(ep("0",1),ep("0",2)),[])
        self.assertEqual(m.diff(ep("0",1),ep(".1",1))[0]["kind"],"endpoint_pool_or_terms_change_review")

    def test_do_not_retry_anonymous_429(self):
        row={"id":q.MODELS["ovhcloud"],"pricing":{"prompt":"0","completion":"0"}}
        with patch.object(q,"catalog",return_value=({"http":200},[row])), patch.object(
           q,"http",return_value=({"http":429,"retry_after":"2076456"},{})) as h:
            self.assertEqual(q.anon("ovhcloud")["result"],"not_verified")
            h.assert_called_once()

    def test_scoped_429_and_generation_length(self):
        self.assertEqual(p.classify("kilo",429,{}),"scope_unknown")
        self.assertEqual(p.classify("kilo",429,{"limit_source":"upstream_provider_shared_pool"}),"upstream_pool")
        self.assertEqual(p.classify("openrouter",429,{"daily_remaining":0}),"platform_account_daily_exhausted")
        self.assertEqual(p.classify("openrouter",200,{"finish_reason":"length"}),"generation_not_complete")

    def test_honors_long_server_hold(self):
        self.assertEqual(p.hold_until("ovhcloud",429,{"retry_after":"2076456"},100,110),2076556)
        self.assertIsNone(p.hold_until("kilo",429,{},100,100))
        self.assertEqual(p.hold_until("openrouter",429,{"platform_reset_unix_ms":120000,"retry_after":"5"},100,105),120)

    def test_joint_context_caps_and_shared_budget(self):
        self.assertTrue(p.within_context(1000,400,10,2000,1100,500))
        self.assertFalse(p.within_context(1000,400,10,2000,1100,300))
        self.assertFalse(p.within_context(1000,400,10,1400))
        self.assertEqual(p.upper_bound({"shared_ip_requests":100,"time":1800},
                                      {"shared_ip_requests":2,"time":50}),36)
        self.assertIsNone(p.upper_bound({"shared_ip_requests":100},{"unknown_tokens":1000}))
