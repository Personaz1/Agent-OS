"""Evidence-based skill lifecycle recommendations; owner decides, never a model."""
import hashlib
import json
import time
import demo_mode
import skill_evaluation
import skill_statistics
import procedural_memory as p

POLICY="review-v1"

def init(q):
    skill_evaluation.init(q)
    with q.db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS skill_decisions(
            id INTEGER PRIMARY KEY, skill_id INTEGER NOT NULL,
            version INTEGER NOT NULL, model TEXT NOT NULL,
            fingerprint TEXT NOT NULL, recommendation TEXT NOT NULL,
            action TEXT NOT NULL, evidence_json TEXT NOT NULL, created REAL NOT NULL,
            UNIQUE(skill_id,fingerprint))""")

def recommendations(c,model):
    stats={(r["skill_id"],r["version"]):r for r in skill_statistics.report_in_transaction(c) if r["model"]==model}
    result=[]
    for skill in c.execute("SELECT * FROM procedural_skills WHERE active_version IS NOT NULL ORDER BY id DESC LIMIT 100").fetchall():
        version=skill["active_version"]
        row=c.execute("SELECT * FROM procedural_versions WHERE skill_id=? AND version=?",(skill["id"],version)).fetchone()
        usable=bool(row and p.valid(c,row,skill["project"]))
        evidence=stats.get((skill["id"],version))
        if not usable:
            recommendation="source_revoked"
        elif not evidence or evidence["signal"]=="insufficient_sample":
            recommendation="collect_more"
        elif evidence["signal"]=="negative_signal":
            recommendation="consider_disable"
        elif evidence["signal"]=="positive_signal":
            recommendation="consider_keep"
        else:
            recommendation="inconclusive"
        payload={"policy":POLICY,"skill_id":skill["id"],"version":version,"model":model,
                 "recommendation":recommendation,"evidence":evidence,
                 "usable":usable}
        fingerprint=hashlib.sha256(json.dumps(payload,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        decision=c.execute("SELECT action,created FROM skill_decisions WHERE skill_id=? AND fingerprint=?",(skill["id"],fingerprint)).fetchone()
        result.append({**payload,"fingerprint":fingerprint,"name":skill["name"],"project":skill["project"],
                       "decision":dict(decision) if decision else None})
    return result

def report(q):
    if demo_mode.enabled():
        return []
    init(q)
    with q.db() as c:
        c.execute("BEGIN")
        return recommendations(c,q.LOCAL_MODEL)

def decide(q,skill_id,fingerprint,action):
    if demo_mode.enabled():
        raise ValueError("Skill decisions are disabled in demo")
    if action not in ("acknowledge","disable"):
        raise ValueError("Unknown decision")
    init(q)
    with q.db() as c:
        c.execute("BEGIN IMMEDIATE")
        row=next((x for x in recommendations(c,q.LOCAL_MODEL) if x["skill_id"]==skill_id),None)
        if not row or row["fingerprint"]!=fingerprint:
            raise ValueError("Evidence or active version changed; review again")
        if row["decision"]:
            raise ValueError("This recommendation was already acknowledged")
        if action=="disable":
            if row["recommendation"] not in ("consider_disable","source_revoked"):
                raise ValueError("No current recommendation to disable; use explicit library controls")
            c.execute("UPDATE procedural_skills SET active_version=NULL WHERE id=? AND active_version=?",(skill_id,row["version"]))
        c.execute("""INSERT INTO skill_decisions(skill_id,version,model,fingerprint,recommendation,action,evidence_json,created)
                     VALUES(?,?,?,?,?,?,?,?)""",
                  (skill_id,row["version"],row["model"],fingerprint,row["recommendation"],action,
                   json.dumps(row["evidence"],ensure_ascii=False,sort_keys=True),time.time()))
    return {"ok":True}

def history(q):
    if demo_mode.enabled():
        return []
    init(q)
    with q.db() as c:
        return [dict(r) for r in c.execute("""SELECT d.id,d.skill_id,d.version,d.model,d.recommendation,d.action,d.created,s.name,s.project
            FROM skill_decisions d JOIN procedural_skills s ON s.id=d.skill_id ORDER BY d.id DESC LIMIT 50""")]
