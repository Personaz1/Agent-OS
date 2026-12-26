"""Research policy primitives: no requests, no reservations, no runtime integration."""
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from math import ceil, floor, isfinite
import re

def retry_after(raw, now_s):
    if not isinstance(raw, str):
        return None
    if re.fullmatch(r"[0-9]{1,10}", raw.strip()):
        return int(raw.strip())
    try:
        until=parsedate_to_datetime(raw)
        return max(0,ceil(until.timestamp()-now_s)) if until.tzinfo else None
    except (ValueError,TypeError,OverflowError,OSError):
        return None

def classify(vendor, status, hints):
    """Derive only documented scope signals; don't declare why a naked 429 occurred."""
    if status==200 and hints.get("finish_reason") in ("length","error","content_filter"):
        return "generation_not_complete"
    if status==402:
        return "hold_billing_or_quota"
    if status!=429:
        return "other"
    source=hints.get("limit_source")
    if source=="upstream_provider_shared_pool" or (vendor=="openrouter" and hints.get("provider_code")):
        return "upstream_pool"
    if vendor=="openrouter" and hints.get("daily_remaining")==0:
        return "platform_account_daily_exhausted"
    if vendor=="openrouter" and hints.get("platform_headers_complete") is True:
        return "platform_429_scope_unresolved"
    return "scope_unknown"

def hold_until(vendor,status,hints,local_now_s,local_gate_s):
    candidates=[local_gate_s]
    delay=retry_after(hints.get("retry_after"),local_now_s)
    if delay is not None:
        candidates.append(local_now_s+delay)
    reset=hints.get("platform_reset_unix_ms")
    if vendor=="openrouter" and type(reset) is int and reset>=local_now_s*1000:
        candidates.append(reset/1000)
    # This never accelerates a longer hint (even weeks). No signal means future manual review.
    latest=max(candidates)
    return latest if latest>local_now_s else None

def within_context(prompt_upper, output_cap, headroom, context, max_prompt=None, max_completion=None):
    if any(type(x) is not int or x<0 for x in (prompt_upper,output_cap,headroom,context)):
        return False
    if any(x is not None and (type(x) is not int or x<1) for x in (max_prompt,max_completion)):
        return False
    return (output_cap>0 and prompt_upper+output_cap+headroom<=context and
            (max_prompt is None or prompt_upper<=max_prompt) and
            (max_completion is None or output_cap<=max_completion))

def upper_bound(shared_budgets, reserved_per_job):
    """One homogeneous job class, chosen independent scopes. Missing budget -> no estimate."""
    if not reserved_per_job or set(reserved_per_job)-set(shared_budgets):
        return None
    bounds=[]
    for scope, amount in reserved_per_job.items():
        budget=shared_budgets[scope]
        if (type(amount) not in (int,float) or not isfinite(amount) or amount<=0 or
            type(budget) not in (int,float) or not isfinite(budget) or budget<0):
            return None
        bounds.append(floor(budget/amount))
    return min(bounds)
