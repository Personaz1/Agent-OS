"""One real nonconfidential inference smoke test, using the same quota ledger."""
import os
import time
os.environ["AGENT_OS_DEMO"]="0"
os.environ["AGENT_OS_KILO_ENABLE"]="1"
import orchestrator as q

if __name__=="__main__":
    messages=[{"role":"system","content":"Reply with the single word READY."},{"role":"user","content":"Health check, nonconfidential."}]
    start=time.monotonic()
    try:
        provider,reply=q.route_messages(messages,messages,True)
        print(f"Real inference returned from {provider} in {time.monotonic()-start:.1f}s")
        print(reply[:300])
    except RuntimeError as exc:
        print(f"FAIL: {exc}")
        raise SystemExit(1)
