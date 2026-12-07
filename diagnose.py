"""Real opt-in provider health checks, never demo output or paid fallback."""
import argparse
import os
import time
os.environ["AGENT_OS_DEMO"]="0"
os.environ.setdefault("AGENT_OS_KILO_ENABLE","1")
os.environ.setdefault("AGENT_OS_ANONYMOUS_ENABLE","1")
import provider_config
import orchestrator as q

def main():
    provider_config.load()
    parser=argparse.ArgumentParser()
    parser.add_argument("--provider",choices=["ollama","kilo","gemini","groq","openrouter","ovh","horde","opencode-cloud","pollinations","all"],default="all")
    args=parser.parse_args()
    states=q.providers()
    chosen=[p for p in states if p["id"]==args.provider or (args.provider=="all" and p["enabled"])]
    messages=[{"role":"system","content":"Reply with the single word READY."},{"role":"user","content":"Public nonconfidential health check."}]
    failed=not chosen
    for p in chosen:
        name=p["id"]
        if not p["enabled"]:
            print(name+": DISABLED")
            failed=True
            continue
        start=time.monotonic()
        cloud=name!="ollama"
        try:
            actual,reply=q.route_messages(messages,messages if cloud else None,cloud,only=name)
            print(f"{actual}: OK ({time.monotonic()-start:.1f}s) — {reply[:120]}")
        except RuntimeError as exc:
            print(f"{name}: FAIL ({time.monotonic()-start:.1f}s) — {exc}")
            failed=True
    return int(failed)

if __name__=="__main__":
    raise SystemExit(main())
