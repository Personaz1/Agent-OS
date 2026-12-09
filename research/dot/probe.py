"""Public catalog diagnostics; opt-in anonymous Kilo completion. No credential lookup."""
import argparse
import datetime
from email.utils import parsedate_to_datetime
import re
import json
import time
import http.client
import urllib.error
import urllib.request
from urllib.parse import urlsplit

CATALOGS = {
    "kilo": "https://ai-gateway.kilo.ai/api/v1/models",
    "openrouter": "https://openrouter.ai/api/v1/models",
    "opencode_zen": "https://opencode.ai/inference/openai/v1/models",
}
POLLI_MODELS = "https://text.pollinations.ai/models"
POLLI_CHAT = "https://text.pollinations.ai/v1/chat/completions"
KILO_CHAT = "https://ai-gateway.kilo.ai/api/v1/chat/completions"
MODEL = "liquid/lfm-3-1.7b:free"

class DenyRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def retry_after_seconds(header, now):
    if not isinstance(header, str):
        return None
    header = header.strip()
    if re.fullmatch(r"[0-9]{1,10}", header):
        return int(header)
    try:
        retry_time = parsedate_to_datetime(header)
        if retry_time.tzinfo is None:
            return None
        return max(0, int((retry_time - now).total_seconds()))
    except (ValueError, TypeError, OverflowError):
        return None

def request(url, data=None):
    if urlsplit(url).scheme != "https" or url not in {*CATALOGS.values(), KILO_CHAT, POLLI_CHAT, POLLI_MODELS}:
        raise ValueError("unapproved endpoint")
    start = time.monotonic()
    now = datetime.datetime.now(datetime.timezone.utc)
    req = urllib.request.Request(
        url, data=None if data is None else json.dumps(data).encode(),
        headers={"Accept": "application/json", "Content-Type": "application/json",
                 "User-Agent": "Agent-OS-public-research/1"},
    )
    opener = urllib.request.build_opener(DenyRedirect())
    status, retry, payload, body_state = None, None, {}, "not_read"
    try:
        try:
            res = opener.open(req, timeout=16)
        except urllib.error.HTTPError as error:
            res = error
        with res:
            status = res.status
            retry = retry_after_seconds(res.headers.get("Retry-After"), now)
            raw = res.read(4_000_001)
        if len(raw) > 4_000_000:
            body_state = "over_limit"
        elif not raw.strip():
            body_state = "empty"
        else:
            decoded = json.loads(raw)
            if isinstance(decoded, (dict, list)):
                payload, body_state = decoded, "json"
            else:
                body_state = "unexpected_json_type"
    except (OSError, EOFError, http.client.HTTPException):
        body_state = "io_error"
    except (ValueError, RecursionError):
        body_state = "invalid_json"
    obs = {"endpoint": url, "checked_at": now.isoformat(timespec="seconds"), "http": status,
           "elapsed_ms": round((time.monotonic() - start) * 1000),
           "retry_after_s": retry, "body_state": body_state}
    return obs, payload

def kilo_free(model):
    m = model.get("id")
    price = model.get("pricing") or {}
    return (isinstance(m, str) and m.endswith(":free") and model.get("isFree") is True
            and all(price.get(k) in ("0", "0.0", "0.00", 0) and price.get(k) is not False
                    for k in ("prompt", "completion")))

def catalog(provider):
    obs, payload = request(CATALOGS[provider])
    payload = payload if isinstance(payload, dict) else {}
    if obs["http"] != 200 or not isinstance(payload.get("data"), list):
        return obs, []
    rows = [m for m in payload["data"] if isinstance(m, dict)]
    if provider == "kilo":
        free = [m for m in rows if kilo_free(m)]
    elif provider == "openrouter":
        free = [m for m in rows if str(m.get("id")).endswith(":free")
                and (m.get("pricing") or {}).get("prompt") == "0"
                and (m.get("pricing") or {}).get("completion") == "0"]
    else:
        free = [m for m in rows if str(m.get("id")).endswith("-free")]
    obs.update(row_count=len(rows), free_labels=[
        {"id": m["id"], "tools_advertised": "tools" in (m.get("supported_parameters") or []),
         "may_train": m.get("mayTrainOnYourPrompts")} for m in free])
    return obs, free

def completion(free):
    if not any(m["id"] == MODEL and kilo_free(m) for m in free):
        return {"outcome": "skipped_no_current_zero_price_attestation"}
    obs, payload = request(KILO_CHAT, {
        "model": MODEL, "messages": [{"role": "user", "content": "Reply with exactly the word PONG."}],
        "max_tokens": 128, "temperature": 0, "stream": False})
    payload = payload if isinstance(payload, dict) else {}
    choices = payload.get("choices") or [{}]
    usage = payload.get("usage") or {}
    c = choices[0]
    content = (c.get("message") or {}).get("content")
    cost = usage.get("cost")
    exact = content == "PONG"
    obs.update(model=MODEL, returned_model=payload.get("model"), prompt_tokens=usage.get("prompt_tokens"),
               completion_tokens=usage.get("completion_tokens"), cost=cost,
               exact_match=exact, finish_reason=c.get("finish_reason"),
               outcome="passed" if obs["http"] == 200 and exact and type(cost) in (float, int)
               and cost == 0 else "not_verified")
    return obs

def pollinations(infer=False):
    obs, payload = request(POLLI_MODELS)
    eligible = isinstance(payload, list) and any(
        isinstance(m, dict) and m.get("name") == "openai-fast"
        and m.get("tier") == "anonymous" for m in payload)
    obs.update(model="openai-fast", anonymous_model_listed=eligible)
    if not infer or not eligible or obs["http"] != 200:
        return obs
    answer, data = request(POLLI_CHAT, {
        "model":"openai-fast", "messages":[{"role":"user","content":"Reply with exactly the word PONG."}],
        "max_tokens":24, "stream":False})
    data = data if isinstance(data, dict) else {}
    choices = data.get("choices") or [{}]
    answer.update(model="openai-fast", exact_match=(choices[0].get("message") or {}).get("content") == "PONG",
                  finish_reason=choices[0].get("finish_reason"), payment_mechanism_enabled=False)
    obs["completion"] = answer
    return obs

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--anonymous-completion", action="store_true")
    parser.add_argument("--pollinations-completion", action="store_true")
    args = parser.parse_args()
    checks, free = {}, {}
    for provider in CATALOGS:
        checks[provider], free[provider] = catalog(provider)
    checks["pollinations_classic"] = pollinations(args.pollinations_completion)
    if args.anonymous_completion:
        checks["kilo_completion"] = completion(free["kilo"])
    print(json.dumps(checks, indent=2, sort_keys=True))
if __name__ == "__main__":
    main()
