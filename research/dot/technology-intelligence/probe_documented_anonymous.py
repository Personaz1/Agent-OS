"""One fixed text-only smoke per documented anonymous route; no credentials or payments."""
from datetime import datetime, timezone
import json
from time import monotonic
from urllib import error, request

CANDIDATES={
 "grexlabs":("https://www.grexlabs.in/api/v1/chat/completions","auto:free","https://www.grexlabs.in/free-anonymous-api"),
 "jarvisclaw":("https://api.jarvisclaw.ai/v1/chat/completions","auto/free","https://jarvisclaw.ai/en/free-llm-api"),
}

class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self,*_args,**_kwargs):
        return None

def probe(name):
    url,model,docs=CANDIDATES[name]
    d={"provider_gateway":name,"requested_model":model,"docs":docs,"endpoint":url,
       "checked_at_utc":datetime.now(timezone.utc).isoformat(timespec="seconds"),
       "http":None,"auth":False,"wallet":False,"automatic_retries":0,"independent_upstream":None}
    start=monotonic()
    try:
        req=request.Request(url,data=json.dumps({"model":model,"messages":[{"role":"user","content":"Only output the word PONG."}],"max_tokens":160,"stream":False}).encode(),
                            headers={"Content-Type":"application/json","Accept":"application/json"})
        try:
            res=request.build_opener(NoRedirect()).open(req,timeout=18)
        except error.HTTPError as ex:
            res=ex
        with res:
            d["http"]=res.status
            retry=res.headers.get("Retry-After")
            if retry and retry.isdigit() and len(retry)<=10:
                d["retry_after_seconds"]=int(retry)
            if res.status==200:
                raw=res.read(100_001)
                if len(raw)<=100_000:
                    val=json.loads(raw);v=val["choices"][0]
                    if isinstance(val.get("model"),str) and len(val["model"])<=120 and all(x.isalnum() or x in "/:._-" for x in val["model"]):
                        d["returned_model"]=val["model"]
                    d["finish_reason"]=v.get("finish_reason") if v.get("finish_reason") in ("stop","length","tool_calls","content_filter") else None
                    d["exact_match"]=isinstance(v["message"].get("content"),str) and v["message"]["content"].strip()=="PONG"
    except (OSError,ValueError,TypeError,KeyError,IndexError,AttributeError):
        pass
    d["wall_ms"]=round((monotonic()-start)*1000)
    d["live_inference_exact"]=d["http"]==200 and d.get("exact_match") is True and d.get("finish_reason")=="stop"
    return d

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live",action="store_true",required=True)
    parser.parse_args()
    print(json.dumps({"schema_version":1,"scope":"Anonymous one-shot verification; not independent-capacity evidence","observations":[probe(k) for k in CANDIDATES]},indent=2))
