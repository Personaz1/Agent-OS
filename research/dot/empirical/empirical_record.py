"""Research validation for Empirical Record v1. No application side effects."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
import math

def require(test, reason):
    if not test:
        raise ValueError(reason)

def dt(value):
    out=datetime.fromisoformat(value.replace("Z","+00:00"))
    require(out.tzinfo is not None, "timezone required")
    return out

def digest(data):
    # v1 fixture contract; interoperable producers should agree exact bytes out of band.
    return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(",",":"),ensure_ascii=False,
                                     allow_nan=False).encode("utf-8")).hexdigest()

def validate(record):
    from jsonschema import Draft202012Validator, FormatChecker
    schema=json.loads(Path(__file__).with_name("empirical-record-v1.schema.json").read_text())
    Draft202012Validator(schema,format_checker=FormatChecker()).validate(record)
    p,b,r=record["prediction"],record["baseline"],record["registration"]
    e={x["id"]:x for x in record["evidence"]}
    require(len(e)==len(record["evidence"]), "duplicate evidence id")
    seen=lambda ref,kind:ref in e and e[ref]["kind"]==kind
    recorded=dt(record["recorded_at"])
    origin,target,registered=map(dt,(r["origin"],r["target_at"],r["registered_at"]))
    require(origin<target and registered<=recorded, "invalid origin or registration time")
    if record["kind"] in ("forecast","agent_experiment") and r["mode"]=="prospective":
        require(registered<=origin,"prospective registration followed origin")
    require((p["target"],p["unit"])==(b["target"],b["unit"]), "baseline target or unit mismatch")
    for x in (p["value"], b["value"], *((p["interval"] or {}).values())):
        require(x is None or math.isfinite(x), "nonfinite numeric value")
    if p["interval"] is not None:
        require(p["interval"]["lower"]<=p["interval"]["upper"],"reversed interval")
    for item in e.values():
        require(dt(item["retrieved_at"])<=recorded, "future evidence retrieval")
        if item["available_at"] is not None:
            require(dt(item["available_at"])<=dt(item["retrieved_at"]), "availability after retrieval")
        if item["kind"]=="input" and r["mode"] in ("prospective","retrospective_asof"):
            require(item["available_at"] is not None and dt(item["available_at"])<=origin, "post-origin or unknown input release")
    for o in record["observations"]:
        require((o["target"],o["unit"],dt(o["valid_at"]))==(p["target"],p["unit"],target), "observation target, unit or time mismatch")
        if o["state"]=="observed":
            require(o["value"] is not None and math.isfinite(o["value"]) and seen(o["evidence_id"],"observation")
                    and o["available_at"] is not None and o["source_version"] is not None, "observation lacks evidence")
            row=e[o["evidence_id"]]
            require(row["available_at"] is not None and dt(o["available_at"])==dt(row["available_at"])
                    and o["source_version"]==row["source_version"], "observation provenance mismatch")
        elif o["state"]!="simulated":
            require(o["value"] is None, "missing value must remain null")
    status=record["verdict"]
    if record["kind"]=="scenario":
        require(r["mode"]=="scenario" and status in ("scenario_only","revoked"), "scenario cannot be verified outcome")
        require(all(o["state"]!="observed" for o in record["observations"]), "scenario output is not an observation")
    else:
        require(r["mode"]!="scenario" and status!="scenario_only", "scenario classification requires scenario kind")
    if record["kind"]=="causal_evaluation":
        require(status in ("pending","inconclusive","revoked"), "causal certification outside v1 research profile")
    if status in ("supported","not_supported"):
        require(any(row["kind"]=="registration" and row["uri"]==r["registry_ref"]
                    and row["sha256"]==r["manifest_sha256"] and row["available_at"] is not None
                    and dt(row["available_at"])==registered for row in e.values()),"missing registration artifact")
        require(r["mode"]!="latest_vintage_only" and r["split_role"] in ("locked_holdout","prospective"),"exploratory test cannot certify a verdict")
        require(p["value"] is not None and b["value"] is not None, "missing common baseline or prediction")
        require(any(o["state"]=="observed" for o in record["observations"]), "no factual observation")
        require(all(dt(o["available_at"])>origin for o in record["observations"] if o["state"]=="observed"),
                "target available at origin")
        v,m=record["verification"],record["model"]
        require(v is not None and v["verifier_id"]!=m["producer_id"] and
                v["dependency_group"]!=m["producer_dependency_group"], "non-independent verifier")
        require(seen(v["evidence_id"],"verification"), "missing verification evidence")
        require(max(dt(o["available_at"]) for o in record["observations"] if o["state"]=="observed") <=
                dt(v["verified_at"])<=recorded, "verification timing impossible")
    if status=="revoked":
        rev=record["revocation"]
        require(rev is not None and record["supersedes_id"]==rev["previous_record_id"]!=record["id"]
                and dt(rev["revoked_at"])<=recorded,"invalid revocation linkage")
    else:
        require(record["revocation"] is None,"revocation requires revoked status")
    return record
