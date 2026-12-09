"""Small, keyless R&D metadata collector. No inference, downloads, or execution."""
import argparse
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import sqlite3
import time
import xml.etree.ElementTree as ET
from urllib.parse import quote

import httpx

STATE=Path(os.environ.get("AGENT_OS_STATE","~/.agent-os")).expanduser()
REPOS=("anomalyco/opencode","huggingface/transformers")
QUERY="large language model agent orchestration routing reasoning memory"
UA="Agent-OS research metadata collector/1.0"
ATOM={"a":"http://www.w3.org/2005/Atom","arxiv":"http://arxiv.org/schemas/atom"}

def get(client,url,params=None):
    with client.stream("GET",url,params=params) as response:
        response.raise_for_status()
        data=bytearray()
        for chunk in response.iter_bytes():
            data.extend(chunk)
            if len(data)>4_000_000:
                raise ValueError("metadata response too large")
        return bytes(data)

def clean(value,limit=400):
    return " ".join(str(value or "").split())[:limit]

def record(source,identity,kind,title,url,date,**meta):
    return {"id":identity,"source":source,"kind":kind,"title":clean(title),"url":url,
            "date":date,"metadata":meta,"evidence_status":"source metadata; not independently validated"}

def arxiv(client,days):
    raw=get(client,"https://export.arxiv.org/api/query",
            {"search_query":'(cat:cs.AI OR cat:cs.CL OR cat:cs.LG) AND (ti:agent OR ti:agents OR ti:routing OR ti:reasoning OR ti:LLM)',
             "sortBy":"submittedDate","sortOrder":"descending","max_results":40})
    cutoff=(datetime.now(timezone.utc)-timedelta(days=days)).date().isoformat()
    result=[]
    for entry in ET.fromstring(raw).findall("a:entry",ATOM):
        identity=entry.findtext("a:id","",ATOM).split("/abs/")[-1]
        if not re.fullmatch(r"[A-Za-z0-9./-]{1,80}(v\d+)?",identity):
            continue
        published=entry.findtext("a:published","",ATOM)[:10]
        if published<cutoff:
            continue
        doi=entry.findtext("arxiv:doi","",ATOM).strip().lower()
        canonical=re.sub(r"v\d+$","",identity)
        result.append(record("arxiv","arxiv:"+canonical,"preprint",
            entry.findtext("a:title","",ATOM),"https://arxiv.org/abs/"+identity,published,
            doi=doi or None,version=identity,updated=entry.findtext("a:updated","",ATOM),
            abstract=clean(entry.findtext("a:summary","",ATOM),4000)))
    return result

def crossref(client,days):
    now=datetime.now(timezone.utc)
    raw=get(client,"https://api.crossref.org/works",
        {"query.bibliographic":QUERY,"filter":"from-pub-date:"+(now-timedelta(days=days)).date().isoformat()+
         ",until-pub-date:"+now.date().isoformat()+",type:journal-article","rows":20,
         "sort":"score","order":"desc","select":"DOI,title,published,type,publisher"})
    result=[]
    for item in json.loads(raw)["message"]["items"]:
        doi=str(item.get("DOI","")).strip().lower()
        if not doi.startswith("10.") or "/" not in doi:
            continue
        date_parts=(item.get("published") or {}).get("date-parts",[[]])[0]
        date="-".join(str(x).zfill(2) for x in date_parts)
        titles=item.get("title") or [""]
        result.append(record("crossref","doi:"+doi,"paper",titles[0],
            "https://doi.org/"+quote(doi,safe="/"),date,doi=doi,
            publication_type=item.get("type"),publisher=clean(item.get("publisher"))))
    return result

def hf(client,days):
    raw=get(client,"https://huggingface.co/api/models",
            {"pipeline_tag":"text-generation","sort":"lastModified","direction":-1,"limit":20})
    cutoff=(datetime.now(timezone.utc)-timedelta(days=days)).date().isoformat()
    result=[]
    for item in json.loads(raw):
        name=item.get("id","")
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",name):
            continue
        changed=item.get("lastModified") or ""
        if changed and changed[:10]<cutoff:
            continue
        result.append(record("huggingface","hf:"+name.lower(),"model",name,
            "https://huggingface.co/"+name,changed[:10] or None,
            revision=item.get("sha"),modified=changed or None,
            downloads=item.get("downloads"),likes=item.get("likes")))
    return result

def release(client,repo):
    raw=get(client,"https://api.github.com/repos/"+repo+"/releases/latest")
    item=json.loads(raw)
    if item.get("draft") or item.get("prerelease") or not item.get("id"):
        return []
    tag=item["tag_name"]
    return [record("github","release:"+str(item["id"]),"stable-release",
        repo+" "+tag,"https://github.com/"+repo+"/releases/tag/"+quote(tag,safe=""),
        (item.get("published_at") or "")[:10] or None,repo=repo,tag=tag,
        published_at=item.get("published_at"),target_commitish=item.get("target_commitish"))]

def collect(days=7):
    results,health=[],[]
    with httpx.Client(timeout=httpx.Timeout(20,connect=6),trust_env=False,
                      follow_redirects=False,headers={"User-Agent":UA}) as client:
        jobs=[("arxiv",lambda:arxiv(client,days)),("crossref",lambda:crossref(client,days)),
              ("huggingface",lambda:hf(client,days))]
        jobs.extend(("github:"+repo,lambda repo=repo:release(client,repo)) for repo in REPOS)
        for name,run in jobs:
            try:
                rows=run()
                results.extend(rows)
                health.append({"source":name,"status":"ok","count":len(rows)})
            except httpx.HTTPStatusError as exc:
                health.append({"source":name,"status":"error","http":exc.response.status_code})
            except Exception as exc:
                health.append({"source":name,"status":"error","reason":type(exc).__name__})
            time.sleep(1)
    return list({r["id"]:r for r in results}.values()),health

def store(rows):
    STATE.mkdir(mode=0o700,parents=True,exist_ok=True)
    now=datetime.now(timezone.utc).isoformat()
    new,changed=0,0
    with sqlite3.connect(STATE/"research.sqlite") as db:
        db.execute("""CREATE TABLE IF NOT EXISTS records(id TEXT PRIMARY KEY, payload TEXT NOT NULL,
                   first_seen TEXT NOT NULL,last_seen TEXT NOT NULL)""")
        for row in rows:
            payload=json.dumps(row,ensure_ascii=False,sort_keys=True)
            existing=db.execute("SELECT payload FROM records WHERE id=?",(row["id"],)).fetchone()
            if existing is None:
                new+=1
                db.execute("INSERT INTO records VALUES(?,?,?,?)",(row["id"],payload,now,now))
            else:
                changed+=existing[0]!=payload
                db.execute("UPDATE records SET payload=?,last_seen=? WHERE id=?",(payload,now,row["id"]))
    return new,changed

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days",type=int,default=7,choices=range(1,31),metavar="1..30")
    parser.add_argument("--no-store",action="store_true")
    args=parser.parse_args()
    rows,health=collect(args.days)
    new,changed=(None,None) if args.no_store else store(rows)
    print(json.dumps({"collected_at":datetime.now(timezone.utc).isoformat(),
        "coverage":"bounded recent metadata sample; not exhaustive",
        "source_health":health,"count":len(rows),"new":new,"changed":changed,
        "records":rows},ensure_ascii=False,indent=2))
    return 0 if any(x["status"]=="ok" for x in health) else 2

if __name__=="__main__":
    raise SystemExit(main())
