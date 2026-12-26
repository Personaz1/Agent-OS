"""Reproduce the deterministic contract, without touching networks or credentials."""
import csv
import json
import shlex
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CLASSES = {"anonymous", "recurring", "native_only", "experiment", "evaluation",
           "local", "excluded", "unconfirmed"}

def read(name):
    with (HERE / name).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))

def registry():
    evidence = json.loads((HERE / "tool-roundtrip.json").read_text())["runs"]
    providers = []
    for row in read("providers.tsv"):
        cls = row["class"]
        if cls not in CLASSES:
            raise ValueError(cls)
        row["sources"] = row["sources"].split()
        row["example_models"] = row["example_models"].split()
        row["endpoint"] = row["endpoint"] or None
        row["enabled_by_default"] = False
        row["observed_latency_ms"] = {"kilo": 4103, "pollinations_classic": 6472}.get(row["id"])
        row["quality_benchmark"] = None
        row["tool_roundtrip_evidence"] = [
            {"model": run["model"], "status": run["status"],
             "evidence": "tool-roundtrip.json",
             "run_scope": "single_synthetic_anonymous_roundtrip"}
            for run in evidence if run["provider"] == row["id"]
        ]
        row["would_consider_fallback_after_verification"] = cls in {"anonymous", "recurring", "local"}
        providers.append(row)
    runtimes = []
    for row in read("runtimes.tsv"):
        row["argv"] = shlex.split(row["argv"])
        row["environment"] = dict(item.split("=", 1) for item in row["environment"].split())
        row["sources"] = row["sources"].split()
        row["enabled_by_default"] = False
        row["invocation_forbidden"] = row["id"] == "codex"
        runtimes.append(row)
    return {
        "schema_version": 1,
        "as_of": "2026-12-07",
        "scope": "Research evidence; not production configuration or permission to execute",
        "default_policy": {
            "max_usd": 0, "max_attempts_total": 2, "deadline_seconds": 30,
            "gateway_builtin_tools": False, "allow_paid_fallback": False,
            "fallback_after_stream_or_side_effect": False, "unknown_entitlement": "deny",
            "require_privacy_eligibility": True, "redirects": "deny",
            "missing_quota_or_price": "deny", "transient_429_or_5xx": "cooldown_with_jitter",
            "401_or_403_or_402": "disable_until_reverified"
        },
        "providers": providers, "runtimes": runtimes,
    }

if __name__ == "__main__":
    s = json.dumps(registry(), indent=2, ensure_ascii=False) + "\n"
    if sys.argv[1:] == ["--check"]:
        if (HERE / "registry.json").read_text() != s:
            raise SystemExit("registry.json not reproducible")
    else:
        (HERE / "registry.json").write_text(s, encoding="utf-8")
