"""One capped anonymous Kilo sample; synthetic fixtures, no tools or retries."""
import argparse
import json
import statistics
import time

import probe
from tool_roundtrip import unique_object, unpack

MODEL = "nvidia/nemotron-3.5-lightning:free"
CASES = (
    ("extract_exact_json",
     'Record: zone=E4, open=no, count=12. Return only a JSON object with keys "zone", "open", "count", as string, boolean and integer respectively.',
     {"zone":"E4","open":False,"count":12}),
    ("missing_field",
     'Record: room=blue; seats=8. The record is complete. Return only a JSON object containing the supplied "room" string plus "capacity" set to null unless a field named capacity was explicitly listed. No other keys.',
     {"room":"blue","capacity":None}),
    ("constrained_choice",
     'Choose up to two packages of distinct names with total cost at most 9, maximizing score. A cost 6 score 9; B cost 4 score 7; C cost 5 score 8; D cost 3 score 4. Return only a JSON object with "packages" in alphabetic order and integer "score".',
     {"packages":["B","C"],"score":15}),
)

def exactly(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(exactly(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a)==len(b) and all(exactly(x,y) for x,y in zip(a,b))
    return a == b

def score(content, expected):
    if type(content) is not str or len(content) > 1024:
        return "missing_or_oversize"
    try:
        actual = json.loads(content, object_pairs_hook=unique_object)
    except (ValueError, RecursionError):
        return "not_strict_json"
    return "pass" if exactly(actual, expected) else "wrong_value_or_type"

def run(cap=384):
    if cap not in (384, 768):
        raise ValueError("unapproved token cap")
    cat, rows = probe.catalog("kilo")
    ready = any(m.get("id") == MODEL and probe.kilo_free(m) for m in rows)
    out = {"schema_version":1,"provider":"kilo","model":MODEL,
           "scope":"one ordered set of three simple synthetic cases; not a reliability or SLO estimate",
           "max_tokens":cap,"planned":len(CASES),"catalog_eligible":ready,
           "catalog_check_utc":cat.get("checked_at"),"catalog_http":cat["http"],"cases":[]}
    if not ready:
        out["stop_reason"] = "no_current_free_attestation"
    else:
        for i,(name,prompt,expected) in enumerate(CASES):
            if i:
                time.sleep(2)
            obs, data = probe.request(probe.KILO_CHAT, {
                "model":MODEL, "messages":[{"role":"user","content":prompt}],
                "max_tokens":cap,"stream":False,"temperature":0})
            message, meta = unpack(data)
            credit = meta["cost_usd_reported"]
            case = {"name":name,**obs,**meta,"verdict":"not_scored"}
            usage = data.get("usage") if type(data) is dict else None
            if type(usage) is dict:
                for key in ("completion_tokens", "prompt_tokens"):
                    if type(usage.get(key)) is int:
                        case[key] = usage[key]
                details = usage.get("completion_tokens_details")
                if type(details) is dict and type(details.get("reasoning_tokens")) is int:
                    case["reasoning_tokens"] = details["reasoning_tokens"]
            out["cases"].append(case)
            if obs["http"] != 200 or credit != 0:
                out["stop_reason"] = "http_error_no_auto_retry" if obs["http"] != 200 else "no_zero_cost_report"
                break
            case["verdict"] = score(message.get("content"),expected) if meta["finish_reason"]=="stop" else "unexpected_finish"
    out["attempted"] = len(out["cases"])
    out["passed"] = sum(x["verdict"]=="pass" for x in out["cases"])
    latencies = [x["elapsed_ms"] for x in out["cases"] if x["http"]==200]
    out["median_http_200_ms"] = statistics.median(latencies) if latencies else None
    return out

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--live",action="store_true",required=True)
    p.add_argument("--cap",type=int,choices=(384,768),default=384)
    args = p.parse_args()
    print(json.dumps(run(args.cap),indent=2,sort_keys=True))
