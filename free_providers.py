"""Opt-in free-account API adapters. Never accept model URLs or keys from jobs."""
import os
import time
import httpx

SPECS = {
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
               "gemini-3.5-flash-lite", "GEMINI_API_KEY", 40, 4),
    "groq": ("https://api.groq.com/openai/v1/chat/completions",
             "qwen/qwen3.8-27b", "GROQ_API_KEY", 100, 4),
}

def enabled(name):
    key = SPECS[name][2]
    prefix = "AGENT_OS_" + name.upper()
    return (os.environ.get(prefix+"_ENABLE") == "1"
            and os.environ.get(prefix+"_FREE_ACCOUNT_CONFIRMED") == "1"
            and bool(os.environ.get(key)))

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
            result.append({"id":name,"model":model,"enabled":enabled(name),
                "remaining_rolling_24h":left_day,"remaining_rolling_minute":left_min,
                "limit_rolling_24h":daily,"limit_rolling_minute":minute,
                "cooldown_until":row[0] if row else None,
                "mode":"Opt-in free account only; billing must remain disabled"})
    return result

def request(queue, client, name, messages):
    if not enabled(name):
        raise RuntimeError("disabled or free account not confirmed")
    if not reserve(queue,name):
        raise RuntimeError("local quota or cooldown")
    url,model,key,_,_ = SPECS[name]
    with queue.observe_provider(name):
        queue.progress(name+": request sent; awaiting response")
        r = client.post(url,headers={"Authorization":"Bearer "+os.environ[key]},
                        json={"model":model,"messages":messages,"max_tokens":2048,
                              "stream":False})
        if r.status_code in (402,429):
            with queue.db() as c:
                c.execute("INSERT INTO cooldowns VALUES(?,?) ON CONFLICT(pool) DO UPDATE SET until=MAX(until,excluded.until)",
                          (name,time.time()+(3600 if r.status_code==402 else 300)))
        r.raise_for_status()
        reply = r.json()["choices"][0]["message"]["content"]
        if not isinstance(reply,str) or not reply.strip():
            raise ValueError("empty response")
        queue.progress(name+": response received")
        return name,reply[:50000]
