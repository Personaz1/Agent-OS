"""Private mailbox result delivery: manual by default, opt-in text-only automatic return."""
import fcntl
import hashlib
import json
import os
import re
import subprocess
import time
import agent_mailbox as m
import orchestrator as q

MAX_RESULT=12000
AUTO_PREFIX="[Agent OS] [AUTO] "

def auto_enabled():
    return enabled() and m.cloud_enabled() and bool(os.environ.get("AGENT_OS_MAILBOX_REPO_ID")) and os.environ.get("AGENT_OS_MAILBOX_AUTO_RETURN")=="1"

def enabled():
    return m.mode()=="private" and os.environ.get("AGENT_OS_MAILBOX_RETURN")=="1"

def init():
    q.init()
    with q.db() as c:
        m.init_bindings(c)
        c.execute("""CREATE TABLE IF NOT EXISTS private_mailbox_deliveries(
            job_id INTEGER PRIMARY KEY, fingerprint TEXT NOT NULL,
            comment_id INTEGER NOT NULL, created REAL NOT NULL)""")

def format_result(row):
    result=row["output"]
    if not isinstance(result,str) or not result.strip() or len(result)>MAX_RESULT or any(ord(x)<32 and x not in "\n\t" for x in result):
        raise ValueError("Result is empty, oversized or contains control characters")
    # Render model content as literal text rather than active Markdown/mentions.
    fence="~"*max(3,1+max((len(x) for x in re.findall(r"~+",result)),default=0))
    if len(fence)>200:
        raise ValueError("Unsupported result formatting")
    fingerprint=hashlib.sha256(json.dumps([row["repo_id"],row["issue_id"],row["author"],row["prompt"],result],ensure_ascii=False).encode()).hexdigest()
    notice=("Untrusted model output; task designated for automatic return, not independently reviewed:" if row["prompt"].startswith(AUTO_PREFIX) else "Untrusted model output, reviewed for release by owner:")
    if row["provider"]=="opencode-cloud":
        notice+="\nExecution route: OpenCode Cloud (dispatcher metadata)."
    body="[Agent OS private result v1: "+fingerprint+"]\n\n"+notice+"\n\n"+fence+"text\n"+result+"\n"+fence
    return fingerprint,body

def local_preview(job_id):
    if not enabled():
        raise ValueError("Private result delivery is disabled")
    init()
    with q.db() as c:
        row=c.execute("""SELECT j.*,b.repo,b.repo_id,b.issue_id,b.number,b.author
            FROM jobs j JOIN mailbox_bindings b ON b.job_id=j.id WHERE j.id=?""",(job_id,)).fetchone()
        sent=c.execute("SELECT 1 FROM private_mailbox_deliveries WHERE job_id=?",(job_id,)).fetchone()
    if sent:
        raise ValueError("Result already delivered")
    if not row or row["state"]!="review" or row["engine"]!="analysis" or not m.result_provider_valid(row):
        raise ValueError("Only bound private mailbox analysis results are eligible")
    repo=row["repo"]
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",repo) or repo!=os.environ.get("AGENT_OS_MAILBOX_REPO") or row["source"]!=f"github:{repo.lower()}#{row['number']}" or str(row["author"])!=os.environ.get("AGENT_OS_MAILBOX_AUTHOR_ID"):
        raise ValueError("Mailbox configuration changed")
    pinned=os.environ.get("AGENT_OS_MAILBOX_REPO_ID")
    if pinned and str(row["repo_id"])!=pinned:
        raise ValueError("Mailbox repository identity changed")
    fingerprint,body=format_result(row)
    return {"job_id":job_id,"repo":repo,"repo_id":row["repo_id"],"issue_id":row["issue_id"],
            "number":row["number"],"author":row["author"],"prompt":row["prompt"],
            "fingerprint":fingerprint,"body":body}

def verify_remote(item):
    if m.gh_json("user").get("id")!=item["author"]:
        raise PermissionError("GitHub account does not match mailbox owner")
    metadata=m.gh_json("repos/"+item["repo"])
    if (metadata.get("private") is not True or metadata.get("visibility")!="private") or metadata.get("id")!=item["repo_id"] or metadata.get("full_name","").lower()!=item["repo"].lower():
        raise PermissionError("Mailbox repository identity or privacy changed")
    endpoint=f"repos/{item['repo']}/issues/{item['number']}"
    issue=m.gh_json(endpoint)
    if issue.get("id")!=item["issue_id"] or issue.get("user",{}).get("id")!=item["author"] or issue.get("state")!="open" or issue.get("pull_request") or (issue.get("title") or "")+"\n"+(issue.get("body") or "")!=item["prompt"]:
        raise PermissionError("Original mailbox issue changed")
    return endpoint

def preview(job_id):
    item=local_preview(job_id)
    verify_remote(item)
    return {k:item[k] for k in ("repo","number","fingerprint","body")}

def publish(job_id,fingerprint):
    if not enabled():
        raise ValueError("Private result delivery is disabled")
    # Serialize explicit sends across dashboard processes. No SQLite write lock held over HTTP.
    with (q.DB.parent/"private-mailbox-send.lock").open("a") as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("Another delivery is in progress") from None
        item=local_preview(job_id)
        if item["fingerprint"]!=fingerprint:
            raise ValueError("Result changed; preview again")
        endpoint=verify_remote(item)
        comments=subprocess.run(["gh","api","--hostname","github.com","--paginate",endpoint+"/comments?per_page=100",
                                 "--jq",".[] | {id,body,user_id:.user.id}"],stdin=subprocess.DEVNULL,
                                capture_output=True,text=True,timeout=30,check=True)
        existing=next((x for x in (json.loads(line) for line in comments.stdout.splitlines() if line.strip())
                       if x.get("body")==item["body"] and x.get("user_id")==item["author"]),None)
        if existing:
            comment_id=existing["id"]
        else:
            # Recheck remote and local bindings immediately before the only write.
            verify_remote(item)
            if local_preview(job_id)!=item:
                raise ValueError("Result changed; preview again")
            response=subprocess.run(["gh","api","--hostname","github.com","--method","POST",endpoint+"/comments","--input","-"],
                                    input=json.dumps({"body":item["body"]}),capture_output=True,text=True,timeout=20,check=True)
            data=json.loads(response.stdout)
            if data.get("body")!=item["body"] or data.get("user",{}).get("id")!=item["author"]:
                raise RuntimeError("Delivery response unverified; inspect issue before retry")
            comment_id=data["id"]
        if type(comment_id) is not int or comment_id<=0:
            raise RuntimeError("Delivery response unverified; inspect issue before retry")
        with q.db() as c:
            c.execute("INSERT INTO private_mailbox_deliveries VALUES(?,?,?,?)",(job_id,fingerprint,comment_id,time.time()))
    return {"comment_id":comment_id,"reconciled":bool(existing)}

def auto_recover_failed():
    """Retry marked cloud-only text tasks twice; report final failure without exposing host data."""
    if not auto_enabled():
        return 0
    init()
    with q.db() as c:
        rows=c.execute("""SELECT j.* FROM jobs j JOIN mailbox_bindings b ON b.job_id=j.id
            WHERE b.repo=? AND j.state='failed' AND j.engine='analysis' AND j.external=1
            AND j.prompt LIKE ? AND j.finished IS NOT NULL
            ORDER BY j.finished DESC LIMIT 20""",(os.environ["AGENT_OS_MAILBOX_REPO"],AUTO_PREFIX+"%")).fetchall()
        candidates=[(dict(row),m.cloud_binding(c,row)) for row in rows if row["prompt"].startswith(AUTO_PREFIX)]
    count=0
    for row,binding in candidates[:3]:
        if not binding:
            continue
        try:
            transient=bool(row["error"] and ("No other eligible free provider available" in row["error"] or "No paid fallback" in row["error"]))
            attempts=row["auto_retries"]
            if transient and attempts<2:
                if time.time()-row["finished"]<(180 if attempts==0 else 600):
                    continue
                verify_remote({**binding,"prompt":row["prompt"]})
                with q.db() as c:
                    changed=c.execute("""UPDATE jobs SET state='queued',auto_retries=auto_retries+1,
                        started=NULL,finished=NULL,provider=NULL,output=NULL,error=NULL,
                        progress='Automatic retry queued',updated=?
                        WHERE id=? AND state='failed' AND auto_retries=? AND finished=?""",
                        (time.time(),row["id"],attempts,row["finished"])).rowcount
                count+=changed
                continue
            # Fixed notice, not an inference result. Use the existing owner/repo/issue checks.
            endpoint=verify_remote({**binding,"prompt":row["prompt"]})
            notice="[Agent OS status] Execution blocked. No completed inference result. The automatic retry policy has stopped; supervisor review required."
            comments=subprocess.run(["gh","api","--hostname","github.com","--paginate",endpoint+"/comments?per_page=100",
                "--jq",".[] | {body,user_id:.user.id}"],stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=30,check=True)
            if any(x.get("body")==notice and x.get("user_id")==binding["author"] for x in
                   (json.loads(line) for line in comments.stdout.splitlines() if line.strip())):
                continue
            verify_remote({**binding,"prompt":row["prompt"]})
            subprocess.run(["gh","api","--hostname","github.com","--method","POST",endpoint+"/comments","--input","-"],
                input=json.dumps({"body":notice}),capture_output=True,text=True,timeout=20,check=True)
        except Exception:
            print(f"Mailbox: recovery deferred for job {row['id']}",flush=True)
    return count

def auto_publish_pending():
    """Only explicit AUTO, cloud text analysis, pinned private repo; no host tools."""
    if not auto_enabled():
        return 0
    init()
    with q.db() as c:
        candidates=c.execute("""SELECT j.* FROM jobs j JOIN mailbox_bindings b ON b.job_id=j.id
            WHERE b.repo=? AND j.state='review' AND j.engine='analysis' AND j.external=1
            AND j.prompt LIKE ? AND NOT EXISTS(SELECT 1 FROM private_mailbox_deliveries d WHERE d.job_id=j.id)
            ORDER BY j.id LIMIT 20""",(os.environ["AGENT_OS_MAILBOX_REPO"],AUTO_PREFIX+"%")).fetchall()
        jobs=[row["id"] for row in candidates if row["prompt"].startswith(AUTO_PREFIX)
              and m.result_provider_valid(row) and m.cloud_binding(c,row)]
    count=0
    for job_id in jobs[:3]:
        try:
            item=local_preview(job_id)
            if not auto_enabled() or not item["prompt"].startswith(AUTO_PREFIX):
                continue
            publish(job_id,item["fingerprint"])
            count+=1
            print(f"Mailbox: automatic result delivered for job {job_id}",flush=True)
        except Exception:
            print(f"Mailbox: automatic delivery blocked for job {job_id}; result retained",flush=True)
    return count

def status():
    if not enabled():
        return {"enabled":False,"eligible":[],"sent":[]}
    init()
    with q.db() as c:
        rows=c.execute("""SELECT b.job_id FROM mailbox_bindings b JOIN jobs j ON j.id=b.job_id
            WHERE b.repo=? AND j.state='review' AND ((j.external=0 AND j.provider='ollama') OR (j.external=1 AND j.provider IN ('kilo','gemini','groq','openrouter','ovh','horde','opencode-cloud','pollinations')))
            AND j.engine='analysis' AND NOT EXISTS(SELECT 1 FROM private_mailbox_deliveries d WHERE d.job_id=b.job_id)
            ORDER BY b.job_id DESC LIMIT 100""",(os.environ["AGENT_OS_MAILBOX_REPO"],)).fetchall()
        sent=c.execute("SELECT job_id,comment_id FROM private_mailbox_deliveries ORDER BY job_id DESC LIMIT 100").fetchall()
    return {"enabled":True,"auto_enabled":auto_enabled(),"eligible":[r[0] for r in rows],"sent":[dict(r) for r in sent]}
