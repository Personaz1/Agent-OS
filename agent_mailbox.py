"""Owner-authorized, outbound-only GitHub task intake. Text analysis only."""
import os
import re
import json
import subprocess
import httpx
import orchestrator as q
import demo_mode

TEST_REPO="Personaz1/Agent-OS"
TEST_NUMBER=2
TEST_AUTHOR=195683749
TEST_TITLE="[Agent OS] Public smoke test"
TEST_BODY="Non-confidential test task for the Agent OS local mailbox. Produce a concise checklist for verifying a local AI task queue: admission, execution, failure handling and review. Return text only; do not modify files, run commands, access accounts or contact external systems."

def mode():
    if demo_mode.enabled():
        return "disabled"
    if os.environ.get("AGENT_OS_MAILBOX_TEST")=="1":
        return "public-test"
    if os.environ.get("AGENT_OS_MAILBOX_REPO") and os.environ.get("AGENT_OS_MAILBOX_AUTHOR_ID"):
        return "private"
    return "disabled"

CLOUD_PROVIDERS=("kilo","gemini","groq","openrouter","ovh","horde","opencode-cloud","pollinations")

def cloud_enabled():
    return mode()=="private" and os.environ.get("AGENT_OS_MAILBOX_CLOUD")=="1"

def cloud_binding(c,job):
    if not cloud_enabled() or job["engine"]!="analysis":
        return None
    init_bindings(c)
    binding=c.execute("SELECT * FROM mailbox_bindings WHERE job_id=?",(job["id"],)).fetchone()
    if not binding:
        return None
    repo=os.environ.get("AGENT_OS_MAILBOX_REPO")
    pinned=os.environ.get("AGENT_OS_MAILBOX_REPO_ID")
    if not pinned or str(binding["repo_id"])!=pinned or binding["repo"]!=repo or str(binding["author"])!=os.environ.get("AGENT_OS_MAILBOX_AUTHOR_ID") or job["source"]!=f"github:{repo.lower()}#{binding['number']}":
        return None
    return dict(binding)

def authorize_cloud(queue,job):
    if not job["external"]:
        return False
    with queue.db() as c:
        binding=cloud_binding(c,job)
    if not binding:
        return False
    # Fresh read-only checks before any third-party inference.
    import mailbox_return
    mailbox_return.verify_remote({**binding,"prompt":job["prompt"]})
    return True

def result_provider_valid(row):
    return row["provider"] in CLOUD_PROVIDERS if row["external"] else row["provider"]=="ollama"

def init_bindings(c):
    c.execute("""CREATE TABLE IF NOT EXISTS mailbox_bindings(
        job_id INTEGER PRIMARY KEY, repo_id INTEGER NOT NULL, issue_id INTEGER NOT NULL,
        repo TEXT NOT NULL, number INTEGER NOT NULL, author INTEGER NOT NULL)""")


def import_issue(repo, issue, public=False, metadata=None):
    if demo_mode.enabled():
        return None
    if public:
        if mode()!="public-test" or repo!=TEST_REPO or issue.get("number")!=TEST_NUMBER or issue.get("title")!=TEST_TITLE or issue.get("body")!=TEST_BODY:
            return None
        author=TEST_AUTHOR
    else:
        if mode()!="private" or repo!=os.environ.get("AGENT_OS_MAILBOX_REPO"):
            return None
        author=int(os.environ["AGENT_OS_MAILBOX_AUTHOR_ID"])
        pinned=os.environ.get("AGENT_OS_MAILBOX_REPO_ID")
        if pinned and (not metadata or str(metadata.get("id"))!=pinned):
            return None
        if not metadata or (metadata.get("private") is not True or metadata.get("visibility")!="private") or metadata.get("full_name","").lower()!=repo.lower() or type(metadata.get("id")) is not int or type(issue.get("id")) is not int:
            return None
    if issue.get("state")!="open" or issue.get("pull_request") or issue.get("user",{}).get("id")!=author:
        return None
    title=issue.get("title") or ""
    body=issue.get("body") or ""
    number=issue.get("number")
    if not isinstance(number,int) or number<=0 or not title.startswith("[Agent OS] ") or not body.strip() or len(body)>10000:
        return None
    source=f"github:{repo.lower()}#{number}"
    q.init()
    with q.db() as c:
        c.execute("BEGIN IMMEDIATE")
        if c.execute("SELECT 1 FROM jobs WHERE source=?",(source,)).fetchone():
            return None
        # Private cloud mode is an explicit owner opt-in for this dedicated mailbox only.
        job=c.execute("INSERT INTO jobs(project,prompt,source,external,created,engine) VALUES(?,?,?,?,strftime('%s','now'),'analysis')",
                         ("Agent-OS",title+"\n"+body,source,int(public or (cloud_enabled() and bool(pinned))))).lastrowid
        if not public:
            init_bindings(c)
            c.execute("INSERT INTO mailbox_bindings VALUES(?,?,?,?,?,?)",(job,metadata["id"],issue["id"],repo,number,author))
        return job

def gh_json(endpoint):
    p=subprocess.run(["gh","api","--hostname","github.com","--method","GET",endpoint],stdin=subprocess.DEVNULL,
                     capture_output=True,text=True,timeout=20,check=True)
    return json.loads(p.stdout)

def poll():
    current=mode()
    if current=="disabled":
        return []
    if current=="public-test":
        with httpx.Client(timeout=10,trust_env=False,follow_redirects=False) as c:
            r=c.get(f"https://api.github.com/repos/{TEST_REPO}/issues/{TEST_NUMBER}",headers={"Accept":"application/vnd.github+json"})
            r.raise_for_status()
            issue=r.json()
        job=import_issue(TEST_REPO,issue,public=True)
        return [job] if job else []
    repo=os.environ["AGENT_OS_MAILBOX_REPO"]
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",repo):
        raise ValueError("Invalid mailbox repository")
    metadata=gh_json("repos/"+repo)
    if metadata.get("private") is not True or metadata.get("visibility")!="private" or metadata.get("full_name","").lower()!=repo.lower():
        raise ValueError("Private mailbox repository required")
    pinned=os.environ.get("AGENT_OS_MAILBOX_REPO_ID")
    if pinned and str(metadata.get("id"))!=pinned:
        raise ValueError("Mailbox repository identity changed")
    if gh_json("user").get("id")!=int(os.environ["AGENT_OS_MAILBOX_AUTHOR_ID"]):
        raise PermissionError("Mailbox account changed")
    issues=gh_json("repos/"+repo+"/issues?state=open&per_page=100&sort=created&direction=desc")
    jobs=[]
    for issue in reversed(issues):
        job=import_issue(repo,issue,metadata=metadata)
        if job:
            jobs.append(job)
    return jobs

def status():
    return {"mode":mode(),"cloud":cloud_enabled(),"test_issue":TEST_NUMBER if mode()=="public-test" else None,
            "repo":TEST_REPO if mode()=="public-test" else os.environ.get("AGENT_OS_MAILBOX_REPO") if mode()=="private" else None}


# Only a fixed, successful public smoke-test receipt may leave the machine.
# Never publish model output, local identifiers, paths, prompts, keys or client data.
RECEIPT="[Agent OS receipt v1] Public smoke test #2 completed; inference returned a nonempty response. Result retained locally."

def receipt_ready():
    if mode()!="public-test" or os.environ.get("AGENT_OS_MAILBOX_RECEIPT")!="1":
        return False
    q.init()
    with q.db() as c:
        row=c.execute("SELECT state,provider,output FROM jobs WHERE source=? AND prompt=? AND engine='analysis' AND external=1",
                      ("github:"+TEST_REPO.lower()+"#"+str(TEST_NUMBER),TEST_TITLE+"\n"+TEST_BODY)).fetchone()
        return bool(row and row["state"]=="review" and row["provider"] in ("kilo","gemini","groq","openrouter") and row["output"] and row["output"].strip())

def publish_test_receipt():
    if not receipt_ready():
        return False
    q.init()
    with q.db() as c:
        c.execute("CREATE TABLE IF NOT EXISTS mailbox_receipts(issue TEXT PRIMARY KEY)")
        if c.execute("SELECT 1 FROM mailbox_receipts WHERE issue=?",("public-test-2",)).fetchone():
            return False
    # Use the owner's existing authorized GitHub CLI, never a copied session token.
    if gh_json("user").get("id")!=TEST_AUTHOR:
        raise PermissionError("GitHub CLI must be authenticated as mailbox owner")
    endpoint=f"repos/{TEST_REPO}/issues/{TEST_NUMBER}"
    issue=gh_json(endpoint)
    if issue.get("title")!=TEST_TITLE or issue.get("body")!=TEST_BODY or issue.get("user",{}).get("id")!=TEST_AUTHOR or issue.get("state")!="open":
        raise PermissionError("Public test issue changed")
    comments=subprocess.run(["gh","api","--paginate",endpoint+"/comments?per_page=100","--jq",".[] | {body,user_id:.user.id}"],
                            stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=30,check=True)
    found=any(r.get("body")==RECEIPT and r.get("user_id")==TEST_AUTHOR for r in (json.loads(line) for line in comments.stdout.splitlines() if line.strip()))
    if not found:
        subprocess.run(["gh","api","--method","POST",endpoint+"/comments","--input","-"],
                       input=json.dumps({"body":RECEIPT}),capture_output=True,text=True,timeout=20,check=True)
    with q.db() as c:
        c.execute("INSERT OR IGNORE INTO mailbox_receipts VALUES(?)",("public-test-2",))
    return not found
