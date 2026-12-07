"""Role-aware routing with bounded operational adaptation, not model-quality claims."""
import math
import time

ROLE_ORDER={
    "planner":("groq","kilo","gemini","openrouter"),
    "solution":("kilo","groq","openrouter","gemini"),
    "risk":("gemini","openrouter","groq","kilo"),
    "alternatives":("openrouter","gemini","kilo","groq"),
    "reviewer":("groq","openrouter","kilo","gemini"),
}
MIN_OBSERVATIONS=3

def eligible(p):
    return (p.get("enabled") and p.get("id") not in ("ollama","demo")
            and (p.get("cooldown_until") or 0)<=time.time()
            and all(v>0 for k,v in p.items() if k.startswith("remaining_rolling_")))

def operational_score(p,role):
    preferences=ROLE_ORDER.get(role,ROLE_ORDER["planner"])
    try:
        index=preferences.index(p["id"])
    except ValueError:
        index=len(preferences)
    prior=1-index*.12
    h=p.get("health") or {}
    n=max(0,int(h.get("calls") or 0))
    successes=min(n,max(0,int(h.get("successes") or 0)))
    # Preserve the role prior until sufficient observations exist.
    if n<MIN_OBSERVATIONS:
        return prior
    reliability=(successes+2)/(n+3)
    seconds=h.get("mean_seconds")
    speed=1/(1+max(0,seconds)/20) if seconds is not None and math.isfinite(seconds) else .5
    confidence=min(1,n/12)
    # A low remaining quota is discouraged, not treated as provider billing data.
    fractions=[]
    for field,v in p.items():
        if field.startswith("remaining_rolling_"):
            cap=p.get(field.replace("remaining_","limit_"))
            if cap and cap>0:
                fractions.append(min(1,v/cap))
    pressure=min(fractions,default=1)
    return prior + confidence*(.9*(reliability-.67)+.25*(speed-.5)) - .18*(1-pressure)

def order(providers, role, avoid=()):
    ready=[p for p in providers if eligible(p)]
    avoided=set(avoid)
    return [p["id"] for p in sorted(ready,key=lambda p:(p["id"]=="pollinations",p["id"] in avoided,-operational_score(p,role),p["id"]))]

def assign_workers(providers):
    assigned={}
    for role in ("solution","risk","alternatives"):
        choices=order(providers,role,assigned.values())
        if choices:
            assigned[role]=choices[0]
    return assigned

def failover_order(providers):
    """Prefer proven routes by smoothed success probability per second.
    This optimizes time to a nonempty completion, not semantic answer quality.
    Never-verified routes remain available as exploration/fallback candidates.
    """
    def priority(p):
        h=p.get("health") or {}
        n=max(0,int(h.get("calls") or 0))
        successes=min(n,max(0,int(h.get("successes") or 0)))
        mean=h.get("mean_attempt_seconds")
        if not isinstance(mean,(int,float)) or not math.isfinite(mean) or mean<0:
            mean=20.0
        # Beta(1,1) prior and two 20s pseudo-observations stabilize small samples.
        probability=(successes+1)/(n+2)
        duration=(n*mean+40)/(n+2)
        return (successes==0,p["id"]=="pollinations",-probability/duration,p["id"])
    return [p["id"] for p in sorted((p for p in providers if eligible(p)),key=priority)]
