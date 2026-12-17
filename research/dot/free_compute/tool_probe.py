"""One explicit OVHcloud synthetic local-function round-trip, no real tools or retries."""
import argparse
import hashlib
import json
import secrets
from free_compute.public_probe import catalog, gate, http, MODELS, POST
from tool_roundtrip import SCHEMA, QUESTION, TOOL, unpack, validate_call

def run(nonce):
    provider="ovhcloud"
    model=MODELS[provider]
    snap, models=catalog(provider)
    result={"provider":provider,"model":model,"auth":"none","automatic_retries":0,"catalog":snap}
    if not any(m.get("id")==model and gate(provider,m) for m in models or []):
        return result | {"result":"no_current_free_attestation"}
    messages=[{"role":"user","content":QUESTION}]
    body={"model":model,"messages":messages,"tools":[SCHEMA],
          "tool_choice":{"type":"function","function":{"name":TOOL}},"max_tokens":384,"stream":False}
    obs,p=http(POST[provider],body)
    msg,meta=unpack(p)
    call=validate_call(msg)
    result["first"]=obs | meta | {"arguments_verified":call is not None}
    if obs["http"]!=200 or meta["finish_reason"]!="tool_calls" or not call or meta["cost_usd_reported"] not in (0,None):
        return result | {"result":"tool_turn_unverified"}
    validated,args=call
    receipt=f'RECEIPT-{args["a"]+args["b"]}-{nonce}'
    result["receipt_sha256"]=hashlib.sha256(receipt.encode()).hexdigest()
    assistant={"role":"assistant","content":None,"tool_calls":[validated]}
    tool={"role":"tool","content":json.dumps({"receipt":receipt}),"tool_call_id":validated["id"]}
    obs,p=http(POST[provider],body | {"messages":messages+[assistant,tool],"tool_choice":"none"})
    msg,meta=unpack(p)
    exact=msg.get("content")==receipt and not msg.get("tool_calls")
    result["second"]=obs | meta | {"exact_receipt_without_extra_call":exact}
    verified=obs["http"]==200 and meta["finish_reason"]=="stop" and exact and meta["cost_usd_reported"] in (0,None)
    return result | {"result":"roundtrip_verified" if verified else "result_turn_unverified"}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--live",action="store_true",required=True)
    p.parse_args()
    print(json.dumps(run(secrets.token_hex(4)),indent=2))
