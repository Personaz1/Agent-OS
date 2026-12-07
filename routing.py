"""Role-based cloud allocation with quota-aware eligibility. No permission decisions here."""
import time

# Explicit preferences, not benchmark-proven rankings.
ROLE_ORDER={
    "planner":("groq","kilo","gemini","openrouter"),
    "solution":("kilo","groq","openrouter","gemini"),
    "risk":("gemini","openrouter","groq","kilo"),
    "alternatives":("openrouter","gemini","kilo","groq"),
    "reviewer":("groq","openrouter","kilo","gemini"),
}

def eligible(p):
    return (p.get("enabled") and p.get("id") not in ("ollama","demo")
            and (p.get("cooldown_until") or 0)<=time.time()
            and all(v>0 for k,v in p.items() if k.startswith("remaining_rolling_")))

def order(providers, role, avoid=()):
    ready={p["id"] for p in providers if eligible(p)}
    preferences=ROLE_ORDER.get(role,ROLE_ORDER["planner"])
    ranked=[p for p in preferences if p in ready]
    ranked.extend(sorted(ready-set(ranked)))
    return sorted(ranked,key=lambda p:p in avoid)

def assign_workers(providers):
    assigned={}
    for role in ("solution","risk","alternatives"):
        choices=order(providers,role,assigned.values())
        if choices:
            assigned[role]=choices[0]
    return assigned
