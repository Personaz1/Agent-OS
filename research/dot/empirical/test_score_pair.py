from unittest import TestCase

from empirical_record import validate
from score_pair import RULE, score
from test_empirical_record import fixture


class ScorePairTests(TestCase):
    def test_only_observation_changes_and_flips_grade(self):
        positive, negative = fixture(), fixture()
        negative["observations"][0]["value"] = 4
        self.assertIs(validate(negative), negative)
        self.assertEqual(score(positive, policy=RULE), {
            "status": "consistent", "computed": "supported",
            "candidate_error": "1", "baseline_error": "3",
        })
        self.assertEqual(score(negative, policy=RULE), {
            "status": "conflict", "computed": "not_supported",
            "candidate_error": "6", "baseline_error": "4",
        })
        self.assertEqual(negative["verdict"], "supported")  # no rewrite

    def test_tie_is_not_strict_improvement(self):
        record = fixture()
        record["observations"][0]["value"] = 9
        self.assertEqual(score(record, policy=RULE)["computed"], "not_supported")

    def test_negative_claim_is_consistent_when_baseline_is_better(self):
        record = fixture()
        record["observations"][0]["value"] = 4
        record["verdict"] = "not_supported"
        self.assertEqual(score(record, policy=RULE)["status"], "consistent")

    def test_policy_not_chosen_by_record(self):
        record = fixture()
        self.assertEqual(score(record, policy="unknown")["status"], "unverified")
        record["registration"]["acceptance_rule"] = "trust the reported verdict"
        self.assertEqual(score(record, policy=RULE)["status"], "unverified")

    def test_duplicate_observation_does_not_get_a_grade(self):
        record = fixture()
        record["observations"].append(dict(record["observations"][0]))
        self.assertEqual(score(record, policy=RULE)["status"], "unverified")

    def test_narrative_does_not_determine_grade(self):
        record = fixture()
        record["hypothesis"] = "The baseline will always win."
        self.assertEqual(score(record, policy=RULE), score(fixture(), policy=RULE))
