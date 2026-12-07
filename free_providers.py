"""Opt-in free-account API adapters. Never accept model URLs or keys from jobs."""
import os
import time
import httpx

OVH_URL = "https://oai.endpoints.kepler.ai.cloud.ovh.net/v1/chat/completions"
OVH_MODELS = {"ovh":"Qwen3.8-27B","ovh-mistral":"Mistral-Small-3.2-24B-Instruct-2506","ovh-llama":"Meta-Llama-3_3-70B-Instruct","ovh-oss20":"gpt-oss-20b","ovh-oss120":"gpt-oss-120b"}
KILO_MODELS = {"kilo-laguna":"poolside/laguna-s-2.1:free","kilo-flint":"recursive/flint-v1.1:free"}
ANONYMOUS = {*OVH_MODELS,*KILO_MODELS,"horde"}

SPECS = {
    **{name:(OVH_URL,model,None,100,2) for name,model in OVH_MODELS.items()},
    **{name:("https://ai-gateway.kilo.ai/api/v1/chat/completions",model,None,200,4) for name,model in KILO_MODELS.items()},
    "horde": ("https://oai.aihorde.net/v1/chat/completions", "auto (available volunteer model)", None, 30, 1),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
               "gemini-3.5-flash-lite", "GEMINI_API_KEY", 40, 4),
    "groq": ("https://api.groq.com/openai/v1/chat/completions",
             "qwen/qwen3.8-27b", "GROQ_API_KEY", 100, 4),
}

def enabled(name):
    if name in ANONYMOUS:
        return os.environ.get("AGENT_OS_ANONYMOUS_ENABLE")=="1" and (name not in KILO_MODELS or os.environ.get("AGENT_OS_KILO_ENABLE")=="1")
    key = SPECS[name][2]
    prefix = "AGENT_OS_" + name.upper()
    return (os.environ.get(prefix+"_ENABLE") == "1"
            and os.environ.get(prefix+"_FREE_ACCOUNT_CONFIRMED") == "1"
            and bool(os.environ.get(key)))

def remaining(c, name, now):
    _, _, _, daily, minute = SPECS[name]
    counts = [c.execute("SELECT COUNT(*) FROM attempts WHERE pool=? AND at>?",
                        (name, now-window)).fetchone()[0] for window in (86400,60)]
    if name in KILO_MODELS:
        used=c.execute("SELECT COUNT(*) FROM attempts WHERE pool='kilo' AND at>?",(now-3600,)).fetchone()[0]
        counts[0]=used
        counts[1]=c.execute("SELECT COUNT(*) FROM attempts WHERE pool='kilo' AND at>?",(now-60,)).fetchone()[0]
    if name in OVH_MODELS:
        marks=",".join("?" for _ in OVH_MODELS)
        shared=c.execute(f"SELECT COUNT(*) FROM attempts WHERE pool IN ({marks}) AND at>?",(*OVH_MODELS,now-86400)).fetchone()[0]
        counts[0]=max(counts[0],shared)
    return max(0,daily-counts[0]), max(0,minute-counts[1])

def reserve(queue, name):
    if name in KILO_MODELS:
        return queue.reserve_kilo(name)
    queue.init()
    now = time.time()
    with queue.db() as c:
        c.execute("BEGIN IMMEDIATE")
        if c.execute("SELECT 1 FROM cooldowns WHERE pool=? AND until>?",(name,now)).fetchone():
            return False
        if not all(remaining(c,name,now)):
            return False
        c.execute("INSERT INTO attempts(pool,at) VALUES(?,?)",(name,now))
        c.execute("DELETE FROM attempts WHERE at<?",(now-86400,))
        return True

def status(queue):
    result = []
    with queue.db() as c:
        for name, (_,model,_,daily,minute) in SPECS.items():
            left_day,left_min = remaining(c,name,time.time())
            row = c.execute("SELECT until FROM cooldowns WHERE pool=?",(name,)).fetchone()
            if name in KILO_MODELS:
                shared=c.execute("SELECT until FROM cooldowns WHERE pool='kilo-shared'").fetchone()
                result.append({"id":name,"model":model,"enabled":enabled(name),"group":"kilo",
                    "remaining_rolling_hour":left_day,"limit_rolling_hour":200,
                    "cooldown_until":max(row[0] if row else 0,shared[0] if shared else 0),
                    "mode":"Anonymous Kilo route; shared hourly IP quota"})
                continue
            result.append({"id":name,"model":model,"enabled":enabled(name),
                "remaining_rolling_24h":left_day,"remaining_rolling_minute":left_min,
                "limit_rolling_24h":daily,"limit_rolling_minute":minute,
                "cooldown_until":row[0] if row else None,
                "group":"ovhcloud" if name in OVH_MODELS else name,
                "mode":"Anonymous; no account or billing credential" if name in ANONYMOUS else "Opt-in free account only; billing must remain disabled"})
    return result

def request(queue, client, name, messages):
    if not enabled(name):
        raise RuntimeError("disabled or free account not confirmed")
    if not reserve(queue,name):
        raise RuntimeError("local quota or cooldown")
    url,model,key,_,_ = SPECS[name]
    with queue.observe_provider(name):
        queue.progress(name+": request sent; awaiting response")
        headers={}
        payload={"model":model,"messages":messages,"max_tokens":1024,"stream":False}
        if name in ("ovh","ovh-oss20","ovh-oss120"):
            # Documented non-reasoning mode avoids spending the output budget on hidden reasoning.
            payload["reasoning_effort"]="low" if name.startswith("ovh-oss") else "none"
            payload["max_tokens"]=2048
        elif name=="horde":
            headers={"Authorization":"Bearer 0000000000","X-Title":"Agent OS"}
            catalog=client.get("https://oai.aihorde.net/v1/models",headers=headers)
            catalog.raise_for_status()
            available=[x["id"] for x in catalog.json()["data"] if isinstance(x.get("id"),str) and x["id"]]
            if not available:
                raise RuntimeError("No volunteer chat models available")
            payload["model"]=next((x for x in available if any(t in x.lower() for t in ("qwen","mistral","llama","deepseek","gpt-oss"))),available[0])
            payload["max_tokens"]=512
        elif key is not None:
            headers={"Authorization":"Bearer "+os.environ[key]}
        r = client.post(url,headers=headers,json=payload,timeout=httpx.Timeout(55.0 if name in OVH_MODELS else 90.0 if name in ANONYMOUS else 45.0,connect=6.0))
        if r.status_code in (402,429):
            with queue.db() as c:
                if name in KILO_MODELS and r.status_code==429:
                    c.execute("INSERT INTO cooldowns VALUES('kilo-shared',?) ON CONFLICT(pool) DO UPDATE SET until=MAX(until,excluded.until)",(time.time()+300,))
                c.execute("INSERT INTO cooldowns VALUES(?,?) ON CONFLICT(pool) DO UPDATE SET until=MAX(until,excluded.until)",
                          (name,time.time()+(3600 if r.status_code==402 else 300)))
        r.raise_for_status()
        reply = completion_text(r.json())
        queue.progress(name+": response received")
        return name,reply[:50000]


def completion_text(data):
    """Return final assistant content, never reasoning or tool calls."""
    try:
        choice=data["choices"][0]
        message=choice["message"]
        reason=choice.get("finish_reason")
        reply=message.get("content")
    except (KeyError,IndexError,TypeError,AttributeError):
        raise RuntimeError("Invalid completion envelope") from None
    if not isinstance(reply,str) or not reply.strip():
        if reason=="length":
            raise RuntimeError("Token limit reached before final answer")
        if message.get("reasoning_content") or message.get("reasoning"):
            raise RuntimeError("Reasoning-only response; no final answer")
        raise RuntimeError("Empty final answer")
    if reason=="length":
        raise RuntimeError("Incomplete answer: token limit")
    if reason not in (None,"stop"):
        raise RuntimeError("Non-final completion")
    return reply
