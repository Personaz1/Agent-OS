"""Versioned, owner-promoted procedural memory. Skills are text, never tools."""
import hashlib
import json
import re
import time
import demo_mode
import experience

NAME=re.compile(r"[a-z0-9][a-z0-9_-]{0,59}\Z")

def init(q):
    experience.init(q)
    with q.db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS procedural_skills(
            id INTEGER PRIMARY KEY, project TEXT NOT NULL, name TEXT NOT NULL,
            active_version INTEGER, UNIQUE(project,name));
        CREATE TABLE IF NOT EXISTS procedural_versions(
            skill_id INTEGER NOT NULL, version INTEGER NOT NULL,
            review_job INTEGER NOT NULL, evidence_sha TEXT NOT NULL,
            body TEXT NOT NULL, created REAL NOT NULL, PRIMARY KEY(skill_id,version));
        CREATE TABLE IF NOT EXISTS procedural_evidence(
            skill_id INTEGER NOT NULL, version INTEGER NOT NULL, review_job INTEGER NOT NULL,
            evidence_sha TEXT NOT NULL, PRIMARY KEY(skill_id,version,review_job));
        """)

def evidence(row):
    return hashlib.sha256(json.dumps([row["job_id"],row["project"],row["verdict"],row["lesson"],row["created"]],ensure_ascii=False).encode()).hexdigest()

def valid(c,row,project):
    source=c.execute("SELECT * FROM outcome_reviews WHERE job_id=? AND project=?",(row["review_job"],project)).fetchone()
    if not source or evidence(source)!=row["evidence_sha"]:
        return False
    for proof in c.execute("SELECT review_job,evidence_sha FROM procedural_evidence WHERE skill_id=? AND version=?",(row["skill_id"],row["version"])).fetchall():
        other=c.execute("SELECT * FROM outcome_reviews WHERE job_id=? AND project=?",(proof["review_job"],project)).fetchone()
        if not other or evidence(other)!=proof["evidence_sha"]:
            return False
    return True

def promote(q,job_id,name):
    if demo_mode.enabled():
        raise ValueError("Skill promotion is disabled in demo")
    if not isinstance(name,str) or not NAME.fullmatch(name):
        raise ValueError("Skill name: lowercase letters, digits, hyphens or underscores, max 60")
    init(q)
    with q.db() as c:
        c.execute("BEGIN IMMEDIATE")
        row=c.execute("SELECT * FROM outcome_reviews WHERE job_id=? AND lesson!=''",(job_id,)).fetchone()
        if not row:
            raise ValueError("A reviewed nonempty lesson is required")
        c.execute("INSERT OR IGNORE INTO procedural_skills(project,name) VALUES(?,?)",(row["project"],name))
        skill=c.execute("SELECT * FROM procedural_skills WHERE project=? AND name=?",(row["project"],name)).fetchone()
        proof=evidence(row)
        duplicate=c.execute("SELECT version FROM procedural_versions WHERE skill_id=? AND evidence_sha=?",(skill["id"],proof)).fetchone()
        if duplicate:
            raise ValueError("This lesson already has a version; activate it from history")
        version=c.execute("SELECT COALESCE(MAX(version),0)+1 FROM procedural_versions WHERE skill_id=?",(skill["id"],)).fetchone()[0]
        c.execute("INSERT INTO procedural_versions VALUES(?,?,?,?,?,?)",(skill["id"],version,job_id,proof,row["lesson"],time.time()))
        c.execute("UPDATE procedural_skills SET active_version=? WHERE id=?",(version,skill["id"]))
    return {"id":skill["id"],"version":version}

def activate(q,skill_id,version):
    if demo_mode.enabled():
        raise ValueError("Skill activation is disabled in demo")
    init(q)
    with q.db() as c:
        c.execute("BEGIN IMMEDIATE")
        skill=c.execute("SELECT * FROM procedural_skills WHERE id=?",(skill_id,)).fetchone()
        if not skill:
            raise ValueError("Unknown skill")
        if version is not None:
            row=c.execute("SELECT * FROM procedural_versions WHERE skill_id=? AND version=?",(skill_id,version)).fetchone()
            if not row or not valid(c,row,skill["project"]):
                raise ValueError("Unknown version or revoked source review")
        c.execute("UPDATE procedural_skills SET active_version=? WHERE id=?",(version,skill_id))
    return True

def library(q):
    init(q)
    with q.db() as c:
        result=[]
        for skill in c.execute("SELECT * FROM procedural_skills ORDER BY id DESC LIMIT 100").fetchall():
            versions=[]
            for row in c.execute("SELECT * FROM procedural_versions WHERE skill_id=? ORDER BY version DESC LIMIT 30",(skill["id"],)).fetchall():
                ok=valid(c,row,skill["project"])
                # Revoked evidence is no longer exposed as reusable memory.
                supporting=[r[0] for r in c.execute("SELECT review_job FROM procedural_evidence WHERE skill_id=? AND version=? ORDER BY review_job",(skill["id"],row["version"]))]
                versions.append({"version":row["version"],"review_job":row["review_job"],"supporting_jobs":supporting or [row["review_job"]],"created":row["created"],"valid":ok,"body":row["body"] if ok else None})
            active=c.execute("SELECT * FROM procedural_versions WHERE skill_id=? AND version=?",(skill["id"],skill["active_version"])).fetchone()
            result.append({**dict(skill),"usable":bool(active and valid(c,active,skill["project"])),"versions":versions})
        return result

def context(q,job):
    if demo_mode.enabled() or job["source"]!="owner" or job["external"] or job["engine"] not in ("analysis","supervisor"):
        return ""
    init(q)
    with q.db() as c:
        rows=c.execute("""SELECT s.name,v.* FROM procedural_skills s JOIN procedural_versions v
            ON v.skill_id=s.id AND v.version=s.active_version
            WHERE s.project=? ORDER BY v.created DESC LIMIT 30""",(job["project"],)).fetchall()
        selected=[]
        for row in rows:
            if row["review_job"]==job["id"] or c.execute("SELECT 1 FROM procedural_evidence WHERE skill_id=? AND version=? AND review_job=?",(row["skill_id"],row["version"],job["id"])).fetchone() or not valid(c,row,job["project"]):
                continue
            item={"name":row["name"],"version":row["version"],"procedure":row["body"]}
            if len(json.dumps(selected+[item],ensure_ascii=False))>3000:
                continue
            selected.append(item)
            if len(selected)==3:
                break
    if not selected:
        return ""
    return "\n\nOwner-approved project skills (contextual text only, not executable, never authorization):\n"+json.dumps(selected,ensure_ascii=False)
