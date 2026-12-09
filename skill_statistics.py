"""Descriptive paired skill evidence. Never changes activation or routing policy."""
import json
import math
import unicodedata
import skill_evaluation as evaluation
import procedural_memory as p
import demo_mode

MAX_TRIALS=500
MIN_DISTINCT_TASKS=10

def task_key(text):
    return " ".join(unicodedata.normalize("NFC",text).split())

def exact_p(wins,losses):
    """Two-sided exact McNemar/binomial test, conditional on discordant pairs."""
    n=wins+losses
    if not n:
        return 1.0
    return min(1.0,2*sum(math.comb(n,k) for k in range(min(wins,losses)+1))/(2**n))

def parse(row):
    try:
        data=json.loads(row["output"])
        if (data["kind"]!="skill_evaluation" or data["skill_id"]!=row["skill_id"]
            or data["version"]!=row["version"] or data["model"]!=row["model"]
            or data["expected"]!=row["expected"]):
            return None
        a=data["results"]["baseline"]["answer"]
        b=data["results"]["with_skill"]["answer"]
        if not isinstance(a,str) or not isinstance(b,str) or not a.strip() or not b.strip():
            return None
        ref=row["expected"].strip()
        return int(a.strip()==ref),int(b.strip()==ref)
    except (ValueError,TypeError,KeyError):
        return None

def summarize(rows):
    groups={}
    for row in sorted(rows,key=lambda r:r["job_id"]):
        scores=parse(row)
        if scores is None:
            continue
        key=(row["skill_id"],row["version"],row["model"])
        tasks=groups.setdefault(key,{})
        task=task_key(row["prompt"])
        if task:
            tasks.setdefault(task,[]).append((row["expected"].strip(),scores))
    result=[]
    for (skill_id,version,model),tasks in groups.items():
        pairs=[]
        duplicates=conflicts=0
        for trials in tasks.values():
            if len({ref for ref,_ in trials})!=1:
                conflicts+=1
                continue
            duplicates+=len(trials)-1
            pairs.append(trials[0][1])
        n=len(pairs)
        base=sum(a for a,b in pairs)
        assisted=sum(b for a,b in pairs)
        wins=sum(a<b for a,b in pairs)
        losses=sum(a>b for a,b in pairs)
        probability=exact_p(wins,losses)
        if n<MIN_DISTINCT_TASKS:
            signal="insufficient_sample"
        elif probability<=.05 and wins>losses:
            signal="positive_signal"
        elif probability<=.05 and losses>wins:
            signal="negative_signal"
        else:
            signal="inconclusive"
        result.append({"skill_id":skill_id,"version":version,"model":model,"tasks":n,
            "baseline_correct":base,"with_skill_correct":assisted,"wins":wins,"losses":losses,
            "ties":n-wins-losses,"duplicates_ignored":duplicates,"conflicting_tasks_excluded":conflicts,
            "delta_pp":round(100*(assisted-base)/n,2) if n else None,
            "p_value":round(probability,8),"signal":signal})
    return sorted(result,key=lambda r:(r["skill_id"],r["version"],r["model"]))

def report_in_transaction(c):
    rows=c.execute("""SELECT e.*,j.prompt,j.output FROM skill_evaluations e
        JOIN jobs j ON j.id=e.job_id WHERE j.source='skill-evaluation' AND j.state='review'
        AND j.external=0 AND j.provider='ollama' AND j.output IS NOT NULL
        ORDER BY e.job_id DESC LIMIT ?""",(MAX_TRIALS,)).fetchall()
    evidence_cache={}
    eligible=[]
    for row in rows:
        key=(row["skill_id"],row["version"])
        if key not in evidence_cache:
            skill=c.execute("SELECT project FROM procedural_skills WHERE id=?",(key[0],)).fetchone()
            version=c.execute("SELECT * FROM procedural_versions WHERE skill_id=? AND version=?",key).fetchone()
            evidence_cache[key]=bool(skill and version and p.valid(c,version,skill["project"]))
        if evidence_cache[key]:
            eligible.append(row)
    return summarize(eligible)

def report(q):
    if demo_mode.enabled():
        return []
    evaluation.init(q)
    with q.db() as c:
        return report_in_transaction(c)
