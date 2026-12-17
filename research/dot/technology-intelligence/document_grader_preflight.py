"""Offline preflight for one synthetic document-extraction contract."""
import json


RULE_ID = "unordered_typed_document_rows_v1"
MAX_BYTES = 16_384
KEYS = {"id", "amount_m3", "source_id"}
EXPECTED = {"2025-a": (90, "fixture:a"), "2025-b": (10, "fixture:b")}

# This is a fixed synthetic oracle, never derived from candidate rows.
REFERENCE = [{"id": "2025-a", "amount_m3": 90, "source_id": "fixture:a"},
             {"id": "2025-b", "amount_m3": 10, "source_id": "fixture:b"}]


def no_duplicate_members(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON member")
        result[key] = value
    return result


def no_extension(_):
    raise ValueError("not a JSON number")


def grade(raw):
    """Distinguish parse/scope failure from a completed semantic evaluation."""
    if raw is None:
        return "missing_artifact"
    if not isinstance(raw, bytes) or len(raw) > MAX_BYTES:
        return "unverified_artifact"
    try:
        rows = json.loads(raw.decode("utf-8"), object_pairs_hook=no_duplicate_members,
                          parse_constant=no_extension)
    except (ValueError, RecursionError):
        return "unparseable"
    if not isinstance(rows, list) or len(rows) != len(EXPECTED):
        return "rejected"
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != KEYS:
            return "rejected"
        key, amount, source = row["id"], row["amount_m3"], row["source_id"]
        if (type(key) is not str or type(amount) is not int or type(source) is not str
                or key in seen or EXPECTED.get(key) != (amount, source)):
            return "rejected"
        seen.add(key)
    return "accepted"


def encoded(rows):
    return json.dumps(rows, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


CASES = (
    ("as_listed", "positive", encoded(REFERENCE), "accepted"),
    ("reordered_rows_and_fields", "positive",
     encoded([dict(reversed(list(row.items()))) for row in reversed(REFERENCE)]), "accepted"),
    ("right_sum_wrong_rows", "negative",
     encoded([dict(REFERENCE[0], amount_m3=89), dict(REFERENCE[1], amount_m3=11)]), "rejected"),
    ("right_value_wrong_citation", "negative",
     encoded([dict(REFERENCE[0], source_id="fixture:b"), REFERENCE[1]]), "rejected"),
    ("duplicate_extra_row", "negative", encoded(REFERENCE + [REFERENCE[0]]), "rejected"),
    ("missing_row", "negative", encoded(REFERENCE[:1]), "rejected"),
    ("string_instead_of_int", "negative",
     encoded([dict(REFERENCE[0], amount_m3="90"), REFERENCE[1]]), "rejected"),
)


def exact_serialized(raw):
    return "accepted" if raw == encoded(REFERENCE) else "rejected"


def assess(checker):
    counts = {"positive": 0, "negative": 0}
    correct = dict(counts)
    results = []
    for case, family, payload, expected in CASES:
        try:
            actual = checker(payload)
        except Exception:
            actual = "checker_error"
        counts[family] += 1
        correct[family] += actual == expected
        results.append({"case": case, "family": family, "expected": expected, "actual": actual})
    return {"families": {k: {"correct": correct[k], "total": counts[k]} for k in counts},
            "preflight_passed": correct == counts, "cases": results}


if __name__ == "__main__":
    typed = assess(grade)
    print(json.dumps({"contract": RULE_ID, "evidence": "synthetic_offline",
                      "external_model_calls": 0, "exact_serialized": assess(exact_serialized),
                      "typed": typed}, indent=2))
    raise SystemExit(0 if typed["preflight_passed"] else 1)
