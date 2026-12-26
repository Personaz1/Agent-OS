"""Research reporting only: fixed matched task panel, with no routing effects."""
from collections import Counter
import json

OUTCOMES = ("accepted", "rejected", "blocked", "unverified")


def nonnegative(x):
    return type(x) is int and x >= 0


def ratio(a, b):
    return a / b if b and a is not None else None


def report(rows, expected_ids, *, setup_seconds=None):
    if not expected_ids or len(set(expected_ids)) != len(expected_ids):
        raise ValueError("invalid preregistered task panel")
    ids = [row["task_id"] for row in rows]
    if len(set(ids)) != len(ids) or set(ids) != set(expected_ids):
        raise ValueError("missing, extra, or duplicate task")
    if setup_seconds is not None and not nonnegative(setup_seconds):
        raise ValueError("invalid setup time")

    counts = Counter()
    seconds = dict.fromkeys(OUTCOMES, 0)
    unknown = dict.fromkeys(OUTCOMES, 0)
    calls = 0
    for row in rows:
        status = row["outcome"]
        attempts = row["calls_attempted"]
        elapsed = row["human_verification_seconds"]
        if (status not in OUTCOMES or not nonnegative(attempts)
                or (elapsed is not None and not nonnegative(elapsed))):
            raise ValueError("invalid outcome, attempted calls, or time")
        counts[status] += 1
        calls += attempts
        if elapsed is None:
            unknown[status] += 1
        else:
            seconds[status] += elapsed
    accepted = counts["accepted"]
    total_time = None if any(unknown.values()) else sum(seconds.values())
    return {
        "assigned_tasks": len(ids), "outcomes": {k: counts[k] for k in OUTCOMES},
        "model_calls_attempted": calls,
        "known_verification_seconds_by_outcome": seconds,
        "tasks_with_unknown_seconds_by_outcome": unknown,
        "total_human_verification_seconds": total_time,
        "one_time_checker_setup_seconds": setup_seconds,
        "strict_acceptance_rate": ratio(accepted, len(ids)),
        "accepted_per_100_attempted_calls": ratio(100 * accepted, calls),
        "verification_seconds_per_accepted_task": ratio(total_time, accepted),
    }


def demo():
    panel = [f"synthetic-{i:02}" for i in range(40)]

    def arm(accepted, calls, seconds):
        rows = []
        for i, tid in enumerate(panel):
            rows.append({"task_id": tid, "outcome": (
                "accepted" if i < accepted else "rejected" if i < 38 else "blocked"),
                "calls_attempted": calls // 40 + (i >= 40 - calls % 40),
                "human_verification_seconds": seconds // 40 + (i >= 40 - seconds % 40)})
        return {"ledger": rows, "metrics": report(rows, panel)}

    return {"evidence": "synthetic_only", "actual_model_calls": 0,
            "single": arm(30, 44, 900), "paired": arm(36, 64, 300)}


if __name__ == "__main__":
    print(json.dumps(demo(), indent=2))
