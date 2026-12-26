"""Public catalog requests, limited anonymous inference only on documented free routes."""
import argparse
import datetime
from decimal import Decimal, InvalidOperation
import json
import re
import time
import urllib.error
import urllib.request

CAT = {
    "kilo":"https://ai-gateway.kilo.ai/api/v1/models",
    "openrouter":"https://openrouter.ai/api/v1/models",
    "ovhcloud":"https://oai.endpoints.kepler.ai.cloud.ovh.net/v1/models",
    "ai_horde":"https://oai.stablehorde.net/v1/models",
}
POST = {
    "ovhcloud":"https://oai.endpoints.kepler.ai.cloud.ovh.net/v1/chat/completions",
    "ai_horde":"https://oai.stablehorde.net/v1/chat/completions",
}
MODELS={"ovhcloud":"Olala-v1.0-mini-7A1B","ai_horde":"koboldcpp/gemma-4-E4B-it"}
LIMIT=4_000_000
OR_LIST="https://openrouter.ai/api/v1/models/"
OR_IDS=("nvidia/nemotron-3.5-lightning:free","google/gemma-4-31b-it:free","liquid/lfm-3-1.7b:free")
ENDPOINTS=tuple(OR_LIST+i+"/endpoints" for i in OR_IDS)
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")

def http(url, payload=None):
    if (payload is None and url not in {*CAT.values(),*ENDPOINTS}
       or payload is not None and (url not in POST.values() or
          payload.get("model") not in [MODELS[k] for k,v in POST.items() if v==url])):
        raise ValueError("outside documented public allowlist")
    req=urllib.request.Request(url,data=None if payload is None else json.dumps(payload).encode(),
        headers={"Accept":"application/json","Content-Type":"application/json","User-Agent":"Agent-OS-public-research/1"})
    snap={"url":url,"checked_at":now(),"http":None,"retry_after":None,"body_state":"not_read"}
    start=time.monotonic()
    obj={}
    try:
        try: resp=urllib.request.build_opener(NoRedirect()).open(req,timeout=22)
        except urllib.error.HTTPError as error: resp=error
        with resp:
            snap["http"]=resp.status
            retry=resp.headers.get("Retry-After")
            snap["retry_after"]=retry if isinstance(retry,str) and re.fullmatch(r"[a-zA-Z0-9 ,:+-]{1,60}",retry) else None
            raw=resp.read(LIMIT+1)
        if len(raw)>LIMIT: snap["body_state"]="oversize"
        elif not raw.strip(): snap["body_state"]="empty"
        else:
            d=json.loads(raw)
            if isinstance(d,dict):
                obj=d
                snap["body_state"]="json"
            else: snap["body_state"]="invalid_shape"
    except (ValueError,RecursionError): snap["body_state"]="invalid_json"
    except (OSError,EOFError): snap["body_state"]="transport_or_read_error"
    snap["elapsed_ms"]=round((time.monotonic()-start)*1000)
    return snap,obj

def is_zero(x):
    try:
        return type(x) in (str,int,float) and Decimal(str(x))==0
    except (InvalidOperation,ValueError):
        return False

def catalog(provider):
    snap,obj=http(CAT[provider])
    rows=obj.get("data") if snap["http"]==200 else None
    return snap,[x for x in rows if isinstance(x,dict)] if isinstance(rows,list) else None

def gate(provider, m):
    if provider=="ai_horde":
        h=m.get("x_horde") or {}
        return type(h.get("workers")) is int and h["workers"]>0
    p=m.get("pricing") or {}
    return all(is_zero(p.get(k)) for k in ("prompt","completion")) and all(
        is_zero(v) for k,v in p.items() if k not in ("currency_unit","discount"))

def anon(provider, expected="PONG"):
    snap, models=catalog(provider)
    model=MODELS[provider]
    out={"provider":provider,"model":model,"auth":"none","automatic_retries":0,"catalog":snap}
    if models is None or not any(m.get("id")==model and gate(provider,m) for m in models):
        return out | {"result":"skipped_no_current_eligibility"}
    obs,p=http(POST[provider],{"model":model,"messages":[{"role":"user","content":"Reply with exactly the word PONG; no quotes or explanation."}],
                            "max_tokens":160 if provider=="ovhcloud" else 48,"temperature":0,"stream":False})
    choices=p.get("choices")
    c=choices[0] if type(choices) is list and choices and type(choices[0]) is dict else {}
    msg=c.get("message") or {}
    text=msg.get("content") if type(msg) is dict else None
    raw=c.get("finish_reason")
    reason=raw if raw in ("stop","length","tool_calls","content_filter") else None
    usable=obs["http"]==200 and type(text) is str and bool(text.strip()) and reason=="stop"
    exact=usable and text.strip()==expected
    out.update(inference=obs,finish_reason=reason,exact=exact,usable_text=usable)
    out["result"]="verified_inference_exact" if exact else "response_not_exact" if usable else "not_verified"
    return out

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--anonymous",choices=POST,required=True)
    opt=p.parse_args()
    print(json.dumps(anon(opt.anonymous),indent=2))
