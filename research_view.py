"""Read the most recent locally generated public research report. No inference."""
import json
from datetime import datetime, timezone
from urllib.parse import urlsplit

HOSTS={"arxiv":"arxiv.org","crossref":"doi.org","github":"github.com","huggingface":"huggingface.co"}

def valid_link(link):
    if not isinstance(link,dict):
        return False
    source,url=link.get("source"),link.get("url")
    if not isinstance(source,str) or not isinstance(url,str) or len(url)>1024:
        return False
    try:
        parts=urlsplit(url)
        return parts.scheme=="https" and parts.netloc==HOSTS.get(source) and not any(ord(c)<33 for c in url)
    except ValueError:
        return False

def latest(state,now=None):
    """Fixed local path, bounded JSON, explicit stale/unavailable status."""
    path=state/"research-reports"/"latest.json"
    try:
        with path.open("rb") as f:
            raw=f.read(256001)
        if len(raw)>256000:
            raise ValueError("Report too large")
        data=json.loads(raw)
        if not isinstance(data,dict):
            raise ValueError("Invalid report")
        generated=datetime.fromisoformat(data["generated_at"])
        if generated.tzinfo is None:
            raise ValueError("Timestamp must have timezone")
        age=((now or datetime.now(timezone.utc))-generated).total_seconds()
        if age< -300:
            raise ValueError("Future report")
        if data.get("status") not in ("ok","partial","failed"):
            raise ValueError("Invalid source status")
        items=[]
        for r in data["items"][:12]:
            fields=("id","title","date","kind","topic","evidence_status")
            if not isinstance(r,dict) or not all(isinstance(r.get(k),str) for k in fields):
                continue
            links=[{k:l[k] for k in ("source","url")} for l in r.get("source_links",[]) if valid_link(l)][:4]
            if not links:
                continue
            items.append({**{k:r[k][:600] for k in fields},"source_links":links})
        counts={}
        for k in ("archive_count","new_count","retrieved_count"):
            value=data.get(k)
            if type(value) is not int or value<0:
                raise ValueError("Invalid count")
            counts[k]=value
        sources=[]
        for r in data["source_health"][:20]:
            if isinstance(r,dict) and isinstance(r.get("source"),str) and r.get("status") in ("ok","error"):
                sources.append({"source":r["source"][:160],"status":r["status"]})
        return {"available":True,"generated_at":generated.isoformat(),"stale":age>36*3600,
                "status":data["status"],**counts,"items":items,"sources":sources,
                "interpretation":"Metadata shortlist; not full-text review or independent scientific validation."}
    except (OSError,ValueError,TypeError,KeyError,AttributeError,OverflowError):
        return {"available":False,"items":[],"sources":[]}
