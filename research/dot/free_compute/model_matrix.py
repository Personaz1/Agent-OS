"""Generate a feature matrix from official public metadata; safe GET-only drift comparison."""
import argparse
from decimal import Decimal
import hashlib
import json
from pathlib import Path
from free_compute.public_probe import catalog, http, ENDPOINTS, CAT, is_zero, gate

ROUTERS={"kilo","openrouter"}
ALIASES={"kilo-auto/free","openrouter/free"}
DOCS={
 "kilo":"https://kilo.ai/docs/gateway/models-and-providers",
 "openrouter":"https://openrouter.ai/docs/api/api-reference/endpoints/list-all-endpoints-for-a-model",
 "ovhcloud":"https://www.ovhcloud.com/en/public-cloud/ai-endpoints/catalog/",
 "ai_horde":"https://oai.stablehorde.net/docs",
}

def eligible(v,m):
    mid=m.get("id","")
    if type(mid) is not str:
        return False
    if v in ROUTERS:
        p=m.get("pricing") or {}
        return (mid.endswith(":free") or mid in ALIASES) and all(is_zero(p.get(k)) for k in ("prompt","completion")) and (v!="kilo" or m.get("isFree") is True)
    if v=="ovhcloud":
        return mid=="Olala-v1.0-mini-7A1B" and gate(v,m)
    return mid in ("koboldcpp/gemma-4-E4B-it",) and gate(v,m)

def integer(value):
    return value if type(value) is int and value>0 else None

def exact_prices(p):
    # Invalid/unknown charges are retained as null rather than turned into zero.
    out={}
    for k,v in sorted((p or {}).items()):
        if k in ("currency_unit","discount"):
            continue
        try:
            val=Decimal(str(v))
            out[k]=str(val.normalize()) if val.is_finite() and val>=0 else None
        except (ValueError,ArithmeticError):
            out[k]=None
    return out

def flags(m):
    raw=m.get("supported_parameters")
    p=set(x for x in raw if type(x) is str) if isinstance(raw,list) else set()
    def f(*names):
        return "advertised" if any(n in p for n in names) else "not_listed"
    return {"tool_calling":f("tools"),"tool_choice":f("tool_choice"),"json_mode":f("response_format"),
            "json_schema":f("structured_outputs"),"reasoning":f("reasoning","reasoning_effort","include_reasoning"),
            "parallel_tool_calls":f("parallel_tool_calls")}

def model_row(v,m):
    mid=m["id"]
    top=m.get("top_provider") or {}
    reasoning=m.get("reasoning") or {}
    caps=flags(m)
    if v=="ovhcloud":
        caps.update(tool_calling="documented",json_schema="documented")
    return {"id":mid,"kind":"dynamic_alias" if mid in ALIASES else "pinned_model_id",
        "max_context_tokens":integer(m.get("context_length")),
        "max_completion_tokens_top_provider":integer(top.get("max_completion_tokens") or m.get("max_completion_tokens")),
        "max_prompt_tokens_top_provider":integer(top.get("max_prompt_tokens") or m.get("max_prompt_tokens")),
        "capabilities":caps,"reasoning_mandatory":reasoning.get("mandatory"),
        "pricing_raw_units_provider":exact_prices(m.get("pricing")),
        "catalog_expiration":m.get("expiration_date"),"may_train":m.get("mayTrainOnYourPrompts"),
        "upstream_hints":sorted(set(m.get("inference_provider_ids") or [])),
        "alias_model_candidates":sorted(set((m.get("autoRouting") or {}).get("models") or [])),
        "provider_docs":DOCS[v],
        "max_concurrent_requests_verified":None,
        "operational_starting_concurrency":1,
    }

def make():
    result={"schema_version":1,
            "scope":"Public GET; catalog claims are not live inference or production permission.",
            "catalogs":{},"openrouter_endpoint_samples":{}}
    for v in CAT:
        obs,data=catalog(v)
        ids=[m.get("id") for m in data or []]
        valid=bool(ids) and all(type(i) is str and i for i in ids) and len(ids)==len(set(ids))
        rows={m["id"]:model_row(v,m) for m in data if eligible(v,m)} if valid else None
        digest=hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(",",":")).encode()).hexdigest() if rows is not None else None
        result["catalogs"][v]={"observation":obs,"row_count":len(data) if data is not None else None,
                                 "structural_sha256":digest,"free_candidates":rows}
    for url in ENDPOINTS:
        obs,d=http(url)
        raw=(d.get("data") or {}).get("endpoints")
        items=[]
        for e in raw if isinstance(raw,list) else []:
            if not isinstance(e,dict):
                continue
            p=exact_prices(e.get("pricing"))
            items.append({"endpoint_tag":e.get("tag"),"provider":e.get("provider_name"),
                          "zero_prompt_completion":all(is_zero(p.get(k)) for k in ("prompt","completion")),
                          "pricing_raw_units_provider":p,"context_tokens":integer(e.get("context_length")),
                          "max_prompt_tokens":integer(e.get("max_prompt_tokens")),
                          "max_completion_tokens":integer(e.get("max_completion_tokens")),
                          "capabilities":flags(e),
                          "last_30m_latency_vendor_metadata":e.get("latency_last_30m"),
                          "last_30m_throughput_vendor_metadata":e.get("throughput_last_30m")})
        result["openrouter_endpoint_samples"][url]={"observation":obs,"endpoints":items,
                      "catalog_complete_for_request":obs.get("http")==200 and isinstance(raw,list)}
    return result

def diff(old,new):
    report=[]
    for vendor,prev in old["catalogs"].items():
        a=prev.get("free_candidates")
        curr=new["catalogs"].get(vendor) or {}
        b=curr.get("free_candidates")
        if type(a) is not dict or type(b) is not dict:
            report.append({"provider":vendor,"kind":"unverified_catalog","auto_enable":False})
            continue
        for model in sorted(a.keys()|b.keys()):
            if model not in b:
                change="free_candidate_removed_hold"
            elif model not in a:
                change="new_free_candidate_review"
            elif a[model]!=b[model]:
                change="material_catalog_change_review"
            else:
                continue
            report.append({"provider":vendor,"model":model,"kind":change,"auto_enable":False})
    aa,bb=old.get("openrouter_endpoint_samples",{}),new.get("openrouter_endpoint_samples",{})
    def structural(snap):
        return sorted(json.dumps({k:v for k,v in item.items() if not k.startswith("last_30m_")},sort_keys=True)
                      for item in snap["endpoints"])
    for url,item in aa.items():
        new_item=bb.get(url,{})
        if not item.get("catalog_complete_for_request") or not new_item.get("catalog_complete_for_request"):
            report.append({"provider":"openrouter","url":url,"kind":"endpoint_catalog_unverified","auto_enable":False})
        elif structural(item)!=structural(new_item):
            report.append({"provider":"openrouter","url":url,"kind":"endpoint_pool_or_terms_change_review","auto_enable":False})
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline",type=Path)
    p.add_argument("--current",type=Path,help="Use an already saved snapshot; no network")
    a=p.parse_args()
    snapshot=json.loads(a.current.read_text()) if a.current else make()
    print(json.dumps(diff(json.loads(a.baseline.read_text()),snapshot) if a.baseline else snapshot,indent=2,sort_keys=True))
