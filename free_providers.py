"""Opt-in free-account API adapters. Never accept model URLs or keys from jobs."""
import os
import fcntl
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import httpx
import opencode_cloud
import routing

ANONYMOUS = {"ovh","horde","pollinations"}
KILO_FREE_MODEL="nvidia/nemotron-3.5-lightning:free"
KILO_CATALOG="https://ai-gateway.kilo.ai/api/v1/models"

SPECS = {
    "pollinations": ("https://text.pollinations.ai/v1/chat/completions","openai-fast",None,20,1),
    "opencode-cloud": ("",opencode_cloud.MODEL,None,30,1),
    "ovh": ("https://oai.endpoints.kepler.ai.cloud.ovh.net/v1/chat/completions", "Qwen3.8-27B", None, 100, 2),
    "horde": ("https://oai.aihorde.net/v1/chat/completions", "auto (available volunteer model)", None, 30, 1),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
               "gemini-3.5-flash-lite", "GEMINI_API_KEY", 40, 4),
    "groq": ("https://api.groq.com/openai/v1/chat/completions",
             "qwen/qwen3.8-27b", "GROQ_API_KEY", 100, 4),
}

def enabled(name):
    if name=="horde":
        return os.environ.get("AGENT_OS_ANONYMOUS_ENABLE")=="1" and os.environ.get("AGENT_OS_HORDE_ENABLE")=="1"
    if name=="pollinations":
        return os.environ.get("AGENT_OS_ANONYMOUS_ENABLE")=="1" and os.environ.get("AGENT_OS_POLLINATIONS_ENABLE")=="1"
    if name=="opencode-cloud":
        return opencode_cloud.enabled()
    if name in ANONYMOUS:
        return os.environ.get("AGENT_OS_ANONYMOUS_ENABLE")=="1"
    key = SPECS[name][2]
    prefix = "AGENT_OS_" + name.upper()
    return (os.environ.get(prefix+"_ENABLE") == "1"
            and os.environ.get(prefix+"_FREE_ACCOUNT_CONFIRMED") == "1"
            and bool(os.environ.get(key)))

def backoff_seconds(response, default=300, now=None):
    """Honor provider Retry-After (seconds or HTTP date), never shorten the local safety pause."""
    header=response.headers.get("Retry-After","").strip()
    if not header:
        return default
    try:
        if header.isascii() and header.isdigit() and len(header)<=10:
            delay=int(header)
        else:
            date=parsedate_to_datetime(header)
            if date.tzinfo is None:
                return default
            import math
            delay=math.ceil((date-(now or datetime.now(timezone.utc))).total_seconds())
        return max(default,delay)
    except (ValueError,TypeError,OverflowError,AttributeError):
        return default

def kilo_catalog_eligible(client, tools=False):
    """Fail closed against the live public catalog; no account or credential lookup."""
    response=client.get(KILO_CATALOG,timeout=httpx.Timeout(12,connect=6))
    response.raise_for_status()
    data=response.json()
    rows=data.get("data") if isinstance(data,dict) else None
    if not isinstance(rows,list):
        return False
    for model in rows:
        if not isinstance(model,dict) or model.get("id")!=KILO_FREE_MODEL or model.get("isFree") is not True:
            continue
        prices=model.get("pricing")
        if not isinstance(prices,dict) or not all(type(prices.get(k)) in (int,float,str) and prices[k] in (0,"0","0.0","0.00") for k in ("prompt","completion")):
            continue
        params=model.get("supported_parameters")
        if tools and (not isinstance(params,list) or not {"tools","tool_choice"}<=set(x for x in params if isinstance(x,str))):
            continue
        return True
    return False

def kilo_final_text(data):
    """A completed response and reported zero cost are both required."""
    if not isinstance(data,dict):
        raise RuntimeError("Invalid Kilo envelope")
    usage=data.get("usage")
    cost=usage.get("cost") if isinstance(usage,dict) else None
    if type(cost) not in (int,float) or cost!=0:
        raise RuntimeError("Zero cost not confirmed by provider")
    choices=data.get("choices")
    if type(choices) is not list or len(choices)!=1 or type(choices[0]) is not dict:
        raise RuntimeError("Invalid Kilo choices")
    reply=completion_text(data)
    if choices[0].get("finish_reason")!="stop" or choices[0].get("message",{}).get("tool_calls"):
        raise RuntimeError("Non-final Kilo text")
    return reply

def remaining(c, name, now):
    _, _, _, daily, minute = SPECS[name]
    counts = [c.execute("SELECT COUNT(*) FROM attempts WHERE pool=? AND at>?",
                        (name, now-window)).fetchone()[0] for window in (86400,60)]
    return max(0,daily-counts[0]), max(0,minute-counts[1])

def reserve(queue, name):
    queue.init()
    now = time.time()
    with queue.db() as c:
        c.execute("BEGIN IMMEDIATE")
        if c.execute("SELECT 1 FROM cooldowns WHERE pool=? AND until>?",(name,now)).fetchone():
            return False
        if not all(remaining(c,name,now)) or not routing.reserve_attempt():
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
            result.append({"id":name,"model":model,"enabled":enabled(name),
                "remaining_rolling_24h":left_day,"remaining_rolling_minute":left_min,
                "limit_rolling_24h":daily,"limit_rolling_minute":minute,
                "cooldown_until":row[0] if row else None,
                "mode":"Official isolated CLI; explicit free model" if name=="opencode-cloud" else "Anonymous; no account or billing credential" if name in ANONYMOUS else "Opt-in free account only; billing must remain disabled"})
    return result

def request(queue, client, name, messages):
    if name!="pollinations":
        return _request(queue,client,name,messages)
    # Serialize across UI and worker processes. Local limit: 20/24h and
    # at least 60 seconds after each attempt. No payment/auth challenge handling.
    if not enabled(name):
        raise RuntimeError("Pollinations reserve disabled")
    with (queue.STATE/"pollinations.lock").open("a") as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("Pollinations busy") from None
        if not reserve(queue,name):
            raise RuntimeError("local quota or cooldown")
        try:
            return _request(queue,client,name,messages,reserved=True)
        finally:
            with queue.db() as c:
                c.execute("INSERT INTO cooldowns VALUES(?,?) ON CONFLICT(pool) DO UPDATE SET until=MAX(until,excluded.until)",
                          (name,time.time()+60))

def _request(queue, client, name, messages, reserved=False):
    if not enabled(name):
        raise RuntimeError("disabled or free account not confirmed")
    if not reserved and not reserve(queue,name):
        raise RuntimeError("local quota or cooldown")
    url,model,key,_,_ = SPECS[name]
    with queue.observe_provider(name):
        queue.progress(name+": request sent; awaiting response")
        if name=="opencode-cloud":
            routing.check_time()
            reply=opencode_cloud.request(messages)
            queue.progress(name+": response received")
            return name,reply
        headers={}
        payload={"model":model,"messages":messages,"max_tokens":1024,"stream":False}
        if name=="pollinations":
            payload["max_tokens"]=1024
        elif name=="ovh":
            # Documented non-reasoning mode avoids spending the output budget on hidden reasoning.
            payload["reasoning_effort"]="none"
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
        routing.check_time()
        r = client.post(url,headers=headers,json=payload,timeout=httpx.Timeout(35.0 if name=="pollinations" else 90.0 if name in ANONYMOUS else 45.0,connect=6.0))
        if r.status_code in (402,429):
            with queue.db() as c:
                c.execute("INSERT INTO cooldowns VALUES(?,?) ON CONFLICT(pool) DO UPDATE SET until=MAX(until,excluded.until)",
                          (name,time.time()+backoff_seconds(r,86400 if name=="pollinations" and r.status_code==402 else 3600 if r.status_code==402 else 300)))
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
