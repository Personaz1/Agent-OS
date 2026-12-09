"""Deterministic, local discovery of recurring reviewed lessons.

Exact normalized matches are evidence of repetition, not semantic equivalence.
No model requests, automatic activation, or changes to permissions.
"""
import hashlib
import json
import time
import unicodedata
import demo_mode
import procedural_memory as p

MAX_ROWS=500
MIN_SUPPORT=2
MAX_SUPPORT=12
MAX_CANDIDATES=20

def normalize(text):
    return " ".join(unicodedata.normalize("NFC",text).split())

def candidates(c):
    grouped={}
    rows=c.execute("""SELECT r.* FROM outcome_reviews r WHERE r.lesson!=''
        AND NOT EXISTS (SELECT 1 FROM procedural_versions v WHERE v.review_job=r.job_id)
        AND NOT EXISTS (SELECT 1 FROM procedural_evidence e WHERE e.review_job=r.job_id)
        ORDER BY r.id DESC LIMIT ?""",(MAX_ROWS,)).fetchall()
    for row in rows:
        key=(row["project"],normalize(row["lesson"]))
        if key[1]:
            grouped.setdefault(key,[]).append(row)
    result=[]
    for (project,_),rows in grouped.items():
        if len(rows)<MIN_SUPPORT:
            continue
        rows=rows[:MAX_SUPPORT]
        proofs=[{"job_id":r["job_id"],"sha":p.evidence(r),"verdict":r["verdict"]} for r in sorted(rows,key=lambda r:r["job_id"])]
        cid=hashlib.sha256(json.dumps([project,proofs],ensure_ascii=False,sort_keys=True).encode()).hexdigest()
        result.append({"id":cid,"project":project,"body":rows[0]["lesson"],"proofs":proofs,"support":len(proofs)})
    return sorted(result,key=lambda r:(-r["support"],r["id"]))[:MAX_CANDIDATES]

def discover(q):
    if demo_mode.enabled():
        return []
    p.init(q)
    with q.db() as c:
        return candidates(c)

def approve(q,candidate_id,name):
    if demo_mode.enabled():
        raise ValueError("Skill discovery is disabled in demo")
    if not isinstance(name,str) or not p.NAME.fullmatch(name):
        raise ValueError("Invalid skill name")
    p.init(q)
    with q.db() as c:
        c.execute("BEGIN IMMEDIATE")
        item=next((x for x in candidates(c) if x["id"]==candidate_id),None)
        if not item:
            raise ValueError("Candidate changed or no longer available; refresh and review again")
        c.execute("INSERT OR IGNORE INTO procedural_skills(project,name) VALUES(?,?)",(item["project"],name))
        skill=c.execute("SELECT id FROM procedural_skills WHERE project=? AND name=?",(item["project"],name)).fetchone()["id"]
        version=c.execute("SELECT COALESCE(MAX(version),0)+1 FROM procedural_versions WHERE skill_id=?",(skill,)).fetchone()[0]
        first=item["proofs"][0]
        c.execute("INSERT INTO procedural_versions VALUES(?,?,?,?,?,?)",(skill,version,first["job_id"],first["sha"],item["body"],time.time()))
        for proof in item["proofs"]:
            c.execute("INSERT INTO procedural_evidence VALUES(?,?,?,?)",(skill,version,proof["job_id"],proof["sha"]))
        c.execute("UPDATE procedural_skills SET active_version=? WHERE id=?",(version,skill))
    return {"id":skill,"version":version,"support":item["support"]}
