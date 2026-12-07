"""Produce a local, deterministic shortlist of public research metadata. No LLM."""
import argparse
from datetime import datetime, timedelta, timezone
import json
import re
import sqlite3

from research_collect import STATE, REPOS

TOPICS={
    "Agent orchestration": (r"\bllm routing\b",r"\bmodel routing\b",r"\bcost.aware\b",r"\bmulti.agent\b",r"\bagent orchestrat",r"\bagent scheduling\b",r"\brepair agent\b",r"\btool use\b",r"\bautonomous agents?\b"),
    "Reasoning and memory": (r"\bllm reasoning\b",r"\bcausal reasoning\b",r"\bcounterfactual reasoning\b",r"\bcontinual learning\b",r"\bagent memory\b",r"\blong.horizon\b",r"\bevidence reinspection\b"),
    "Privacy and defence": (r"\bprompt injection\b",r"\bprivacy games\b",r"\bprivacy leakage\b",r"\bprompt leakage\b",r"\bmulti.turn\b",r"\bagent security\b",r"\badversarial agents?\b"),
    "Civilization modelling": (r"\bspatio.temporal\b",r"\burban sensing\b",r"\bpower grids?\b",r"\benergy systems?\b",r"\bearth observation\b",r"\bworld models?\b"),
}
# Model repositories are only included when explicitly monitored, not ranked by downloads.
MODEL_OWNERS=frozenset(("Qwen","deepseek-ai","google","mistralai","meta-llama","openai","nvidia"))

def select(rows,days=7,limit=12,now=None):
    now=now or datetime.now(timezone.utc)
    cutoff=(now-timedelta(days=days)).date().isoformat()
    end=now.date().isoformat()
    ranked=[]
    for row in rows:
        meta=row.get("metadata") or {}
        title=row.get("title","").lower()
        date=row.get("date") or ""
        if not cutoff<=date<=end:
            continue
        if row.get("kind")=="stable-release":
            if meta.get("repo") not in REPOS:
                continue
            topic,score,reasons="Software releases",5,["Explicit repository watchlist"]
        elif row.get("kind")=="model":
            if row.get("title","").split("/")[0] not in MODEL_OWNERS:
                continue
            topic,score,reasons="Model updates",4,["Explicit publisher watchlist; modification is not a new release"]
        else:
            abstract=str(meta.get("abstract") or "").lower()
            matches=[]
            for topic,patterns in TOPICS.items():
                strong=[p for p in patterns if re.search(p,title)]
                weak=[p for p in patterns if p not in strong and re.search(p,abstract)]
                # Require title evidence or several distinct abstract signals.
                if strong or len(weak)>=2:
                    matches.append((3*len(strong)+len(weak),topic,strong+weak))
            if not matches:
                continue
            score,topic,hits=max(matches)
            reasons=["Topic relevance: "+", ".join(hits)]
        ranked.append({**row,"topic":topic,"relevance":score,"selection_reasons":reasons})
    ranked.sort(key=lambda r:(r["relevance"],r["date"],r["id"]),reverse=True)
    # Merge only explicitly equal DOI identifiers. Keep source records intact.
    unique=[]
    seen={}
    for row in ranked:
        doi=str((row.get("metadata") or {}).get("doi") or "").strip().lower()
        key="doi:"+doi if doi.startswith("10.") and "/" in doi else row["id"]
        if key in seen:
            seen[key]["source_links"].append({"source":row["source"],"url":row["url"]})
            continue
        item={**row,"source_links":[{"source":row["source"],"url":row["url"]}]}
        unique.append(item)
        seen[key]=item
    return unique[:limit]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days",type=int,default=7,choices=range(1,31))
    parser.add_argument("--limit",type=int,default=12,choices=range(1,51))
    args=parser.parse_args()
    path=(STATE/"research.sqlite").resolve()
    with sqlite3.connect(path.as_uri()+"?mode=ro",uri=True) as db:
        rows=[json.loads(p) for (p,) in db.execute("SELECT payload FROM records")]
    picked=select(rows,args.days,args.limit)
    print(json.dumps({"generated_at":datetime.now(timezone.utc).isoformat(),
        "archive_count":len(rows),"selected_count":len(picked),
        "interpretation":"Relevance shortlist, not scientific validation; bounded archive, not exhaustive search.",
        "items":[{k:r[k] for k in ("id","title","date","kind","topic","relevance","source_links","evidence_status")} for r in picked]},ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
