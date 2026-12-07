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


    def test_budget_is_shared_by_parallel_workers(self):
        from concurrent.futures import ThreadPoolExecutor
        from contextvars import copy_context
        budget=routing.AttemptBudget(7,150)
        token=routing.CURRENT_BUDGET.set(budget)
        try:
            with ThreadPoolExecutor(max_workers=8) as pool:
                tasks=[pool.submit(copy_context().run,routing.reserve_attempt) for _ in range(32)]
                self.assertEqual(sum(f.result() for f in tasks),7)
            self.assertEqual(budget.snapshot(),(7,7))
            self.assertFalse(routing.can_start())
        finally:
            routing.CURRENT_BUDGET.reset(token)

    def test_expired_budget_rejects_new_reservations(self):
        budget=routing.AttemptBudget(3,0)
        token=routing.CURRENT_BUDGET.set(budget)
        try:
            self.assertFalse(routing.reserve_attempt())
            self.assertFalse(routing.can_start())
            with self.assertRaises(RuntimeError):
                routing.check_time()
        finally:
            routing.CURRENT_BUDGET.reset(token)

    @patch.dict("os.environ",{"AGENT_OS_DEMO":"0"})
    def test_supervisor_draft_attempts_preserve_review_capacity(self):
        budget=routing.AttemptBudget(7,150)
        token=routing.CURRENT_BUDGET.set(budget)
        calls=[]
        def route(local,cloud,prefer,only=None):
            self.assertTrue(routing.reserve_attempt())
            role=local[0]["content"]
            calls.append(role)
            if "Lead planner" in role and sum("Lead planner" in c for c in calls)==1:
                raise RuntimeError("planner unavailable")
            if "identify failure modes" in role:
                raise RuntimeError("risk worker unavailable")
            return only,"ok"
        try:
            _,out=supervisor.run({"project":"Test","prompt":"analyze","source":"owner","external":True},route,providers=pools)
            self.assertIn("error",json.loads(out)["workers"]["risk"])
            self.assertEqual(sum("identify failure modes" in c for c in calls),1)
            self.assertEqual(sum("Lead reviewer" in c for c in calls),1)
            self.assertLessEqual(budget.snapshot()[0],7)
        finally:
            routing.CURRENT_BUDGET.reset(token)
