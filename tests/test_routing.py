import json
import unittest
from unittest.mock import patch
import routing
import supervisor

def pools():
    return [{"id":x,"enabled":True,"remaining_rolling_24h":5} for x in ("kilo","gemini","groq","openrouter")]

class RoutingTests(unittest.TestCase):
    def test_distinct_workers(self):
        self.assertEqual(len(set(routing.assign_workers(pools()).values())),3)

    def test_skip_disabled_exhausted_and_cooldown(self):
        p=pools()
        p[0]["enabled"]=False
        p[1]["remaining_rolling_24h"]=0
        p[2]["cooldown_until"]=10**12
        self.assertEqual(routing.order(p,"planner"),["openrouter"])

    @patch.dict("os.environ",{"AGENT_OS_DEMO":"0"})
    def test_supervisor_routes_and_reviews(self):
        def route(local,cloud,prefer,only=None):
            self.assertTrue(prefer)
            self.assertIsNotNone(cloud)
            return only,"ok"
        _,out=supervisor.run({"project":"Test","prompt":"analyze","source":"owner","external":True},route,providers=pools)
        data=json.loads(out)
        self.assertEqual(data["provider_count"],4)
        self.assertNotEqual(data["plan_provider"],data["review_provider"])

    @patch.dict("os.environ",{"AGENT_OS_DEMO":"0"})
    def test_fallback(self):
        def route(local,cloud,prefer,only=None):
            if only=="groq":
                raise RuntimeError("unavailable")
            return only,"ok"
        _,out=supervisor.run({"project":"Test","prompt":"analyze","source":"owner","external":True},route,providers=pools)
        self.assertNotEqual(json.loads(out)["plan_provider"],"groq")


    def test_learn_from_real_operational_observations(self):
        p=pools()
        for x in p:
            if x["id"]=="groq":
                x["health"]={"calls":20,"successes":2,"mean_seconds":40}
            if x["id"]=="kilo":
                x["health"]={"calls":20,"successes":20,"mean_seconds":5}
        self.assertEqual(routing.order(p,"planner")[0],"kilo")
        self.assertEqual(routing.order(p,"planner",avoid=("kilo",))[-1],"kilo")

    def test_small_sample_does_not_replace_priors(self):
        p=pools()
        for x in p:
            x["health"]={"calls":1,"successes":0,"mean_seconds":None}
        self.assertEqual(routing.order(p,"planner")[0],"groq")
