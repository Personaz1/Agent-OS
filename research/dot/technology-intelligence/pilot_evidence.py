"""Finite-panel evidence bounds, not a significance test or routing rule."""
from collections import Counter

BOUNDS = {"accepted": (1, 1), "rejected": (0, 0), "blocked": (0, 0),
          "unverified": (0, 1)}


def compare(single, paired, expected_ids):
    """Compare two lists of ledger rows against the same frozen panel."""
    panel = tuple(expected_ids)
    if (not panel or any(type(i) is not str or not i for i in panel)
            or len(set(panel)) != len(panel)):
        raise ValueError("invalid frozen panel")

    def index(rows):
        out = {}
        for row in rows:
            tid, status = row["task_id"], row["outcome"]
            if tid in out or status not in BOUNDS:
                raise ValueError("duplicate task or invalid outcome")
            out[tid] = status
        if set(out) != set(panel):
            raise ValueError("arm does not match frozen panel")
        return out

    a, b = index(single), index(paired)
    lows, highs = [], []
    for tid in panel:
        (alo, ahi), (blo, bhi) = BOUNDS[a[tid]], BOUNDS[b[tid]]
        lows.append(blo - ahi)
        highs.append(bhi - alo)

    def arm(rows):
        counts = Counter(rows.values())
        lo = counts["accepted"]
        return {"counts": {k: counts[k] for k in BOUNDS},
                "possible_correct_counts": [lo, lo + counts["unverified"]]}

    lo, hi = sum(lows), sum(highs)
    return {"assigned_tasks": len(panel), "single": arm(a), "paired": arm(b),
            "strict_paired_minus_single": sum(x == "accepted" for x in b.values())
            - sum(x == "accepted" for x in a.values()),
            "possible_paired_minus_single_counts": [lo, hi],
            "possible_paired_minus_single_fraction": [lo / len(panel), hi / len(panel)]}
