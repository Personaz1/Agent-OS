"""Offline v1 strict absolute-error scorer; never grants trust or promotion."""
from fractions import Fraction

from empirical_record import validate

RULE = "paired_abs_error_strict_v1"


def score(record, *, policy):
    """The caller pins policy independently of the submitted record.

    A consistent grade is necessary, not sufficient, for accepting evidence.
    Invalid records are rejected by validate() before this comparison.
    """
    validate(record)
    registration = record["registration"]
    declared = record["verdict"]
    unknown = {"status": "unverified", "computed": None}
    if (policy != RULE or registration["metric"] != "absolute_error"
            or registration["acceptance_rule"] != "candidate error < baseline error"
            or declared not in ("supported", "not_supported")
            or record["kind"] not in ("forecast", "agent_experiment")):
        return unknown
    observations = record["observations"]
    if len(observations) != 1 or observations[0]["state"] != "observed":
        return unknown

    # Compare exact rational values of the JSON numbers' parsed decimal forms;
    # neither approximate float error subtraction nor model-generated grading.
    observed = Fraction(str(observations[0]["value"]))
    candidate = abs(observed - Fraction(str(record["prediction"]["value"])))
    baseline = abs(observed - Fraction(str(record["baseline"]["value"])))
    computed = "supported" if candidate < baseline else "not_supported"
    return {
        "status": "consistent" if declared == computed else "conflict",
        "computed": computed,
        "candidate_error": str(candidate),
        "baseline_error": str(baseline),
    }
