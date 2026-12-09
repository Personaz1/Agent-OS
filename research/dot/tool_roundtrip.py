"""One bounded, anonymous round-trip for a fixed synthetic function. Never executes model code."""
import argparse
import hashlib
import json
import re
import time
import probe

TOOL = "test_add"
ARGS = {"a": 17, "b": 29}
SCHEMA = {"type":"function","function":{
    "name":TOOL, "description":"Add the two test integers and return a result envelope.",
    "parameters":{"type":"object","properties":{"a":{"type":"integer"},"b":{"type":"integer"}},
                  "required":["a","b"],"additionalProperties":False}}}
QUESTION = "Call test_add exactly once with integer a=17 and b=29 in that order. After the tool result, reply with only its receipt string, no quotes or formatting."
ID_FORMAT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,255}", re.ASCII)

def unique_object(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result

def validate_call(message):
    calls = message.get("tool_calls")
    if type(calls) is not list or len(calls) != 1 or type(calls[0]) is not dict:
        return None
    call = calls[0]
    f, call_id = call.get("function"), call.get("id")
    if (call.get("type") != "function" or type(call_id) is not str or not ID_FORMAT.fullmatch(call_id)
            or type(f) is not dict or f.get("name") != TOOL):
        return None
    raw = f.get("arguments")
    if type(raw) is not str or len(raw) > 160:
        return None
    try:
        args = json.loads(raw, object_pairs_hook=unique_object)
    except (ValueError, RecursionError):
        return None
    if type(args) is not dict or set(args) != set(ARGS):
        return None
    if any(type(args[key]) is not int or args[key] != value for key, value in ARGS.items()):
        return None
    return {"id":call_id,"type":"function","function":{"name":TOOL,"arguments":json.dumps(args)}}, args

def unpack(data):
    data = data if type(data) is dict else {}
    choices = data.get("choices")
    choice = choices[0] if type(choices) is list and len(choices)==1 and type(choices[0]) is dict else {}
    msg = choice.get("message")
    usage = data.get("usage")
    err = data.get("error")
    code = err.get("code") if type(err) is dict else None
    allowed_errors = {"model_rate_limit_exceeded","rate_limit_exceeded","insufficient_quota","invalid_request_error"}
    meta = err.get("metadata") if type(err) is dict else None
    source = meta.get("limit_source") if type(meta) is dict else None
    return (msg if type(msg) is dict else {},
            {"finish_reason":choice.get("finish_reason") if choice.get("finish_reason") in
             ("tool_calls","stop","length","content_filter","function_call") else None,
             "cost_usd_reported":usage.get("cost") if type(usage) is dict and type(usage.get("cost")) in (int,float) else None,
             "error_code": code if type(code) is str and code in allowed_errors else None,
             "limit_scope":"upstream_provider_shared_pool" if source=="upstream_provider_shared_pool" else None})

def eligible(provider, model):
    if provider == "kilo":
        obs, rows = probe.catalog("kilo")
        return obs, any(m.get("id")==model and probe.kilo_free(m)
                        and {"tools","tool_choice"} <= set(m.get("supported_parameters") or [])
                        for m in rows)
    obs, payload = probe.request(probe.POLLI_MODELS)
    return obs, obs["http"] == 200 and type(payload) is list and any(
        type(row) is dict and row.get("name") == model and row.get("tier") == "anonymous"
        and row.get("tools") is True for row in payload)

def roundtrip(provider, model, nonce):
    if provider not in ("kilo","pollinations_classic"):
        raise ValueError("unapproved provider")
    if (provider == "kilo" and not re.fullmatch(r"[a-z0-9_.-]+/[a-z0-9_.-]+:free",model)
            or provider == "pollinations_classic" and model != "openai-fast"):
        raise ValueError("model not eligible even for catalog checking")
    host = probe.KILO_CHAT if provider == "kilo" else probe.POLLI_CHAT
    gate, ok = eligible(provider,model)
    evidence = {"provider":provider,"model":model,"auth":"none","automatic_retries":0,
                "catalog_gate":{k:gate.get(k) for k in ("http","checked_at","body_state")},
                "catalog_eligible":ok,"status":"skipped_catalog_gate"}
    if not ok:
        return evidence
    messages = [{"role":"user","content":QUESTION}]
    body = {"model":model,"messages":messages,"tools":[SCHEMA],
            "tool_choice":{"type":"function","function":{"name":TOOL}},
            "max_tokens":384,"stream":False}
    first, response = probe.request(host,body)
    message, meta = unpack(response)
    step1 = evidence["step1"] = first | meta
    matched = validate_call(message)
    step1["arguments_verified"] = matched is not None
    evidence["status"] = "first_turn_http_or_invalid_tool"
    if first["http"] != 200 or not matched or meta["finish_reason"] != "tool_calls":
        return evidence
    cost = meta["cost_usd_reported"]
    if cost is not None and cost != 0:
        evidence["status"] = "cost_mismatch_stop"
        return evidence
    call, args = matched
    # Pure arithmetic only. Nonce is absent from the first prompt and generated locally.
    receipt = f'RECEIPT-{args["a"]+args["b"]}-{nonce}'
    evidence["receipt_sha256"] = hashlib.sha256(receipt.encode()).hexdigest()
    assistant = {"role":"assistant","content":None,"tool_calls":[call]}
    tool = {"role":"tool","content":json.dumps({"receipt":receipt}),"tool_call_id":call["id"]}
    if provider == "pollinations_classic":
        time.sleep(46)
    second, response = probe.request(host, body | {"messages":messages+[assistant,tool],"tool_choice":"none"})
    message, meta = unpack(response)
    exact = message.get("content") == receipt
    no_call = not message.get("tool_calls")
    evidence["step2"] = second | meta | {"exact_receipt":exact,"no_additional_tool_calls":no_call}
    verified = second["http"] == 200 and exact and no_call and meta["finish_reason"] == "stop"
    if meta["cost_usd_reported"] not in (0,None):
        evidence["status"] = "cost_mismatch_stop"
    else:
        evidence["status"] = "roundtrip_verified" if verified else "second_turn_unverified"
    return evidence

if __name__ == "__main__":
    import secrets
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("provider",choices=("kilo","pollinations_classic"))
    p.add_argument("model")
    p.add_argument("--live",action="store_true",required=True)
    opt=p.parse_args()
    print(json.dumps(roundtrip(opt.provider,opt.model,secrets.token_hex(4)),indent=2,sort_keys=True))
