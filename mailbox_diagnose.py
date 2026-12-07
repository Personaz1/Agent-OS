"""Read-only end-to-end mailbox diagnostic. Never posts, imports or runs inference."""
import argparse
from contextlib import closing
import json
import os
import sqlite3
import agent_mailbox as m
import mailbox_config as config
import orchestrator as q
import mailbox_return as delivery

def local_state(data,issue):
    if not q.DB.is_file():
        return None,None
    with closing(sqlite3.connect(q.DB.resolve().as_uri()+"?mode=ro",uri=True,timeout=5)) as c:
        c.row_factory=sqlite3.Row
        tables={x[0] for x in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"jobs","mailbox_bindings"}.issubset(tables):
            return None,None
        row=c.execute("""SELECT j.*,b.repo_id,b.issue_id,b.author,b.repo,b.number
            FROM jobs j JOIN mailbox_bindings b ON b.job_id=j.id
            WHERE b.repo_id=? AND b.issue_id=? AND b.author=? AND b.repo=? AND b.number=?""",
            (data["repo_id"],issue["id"],data["author"],data["repo"],issue["number"])).fetchone()
        if row is None:
            return None,None
        sent=c.execute("SELECT * FROM private_mailbox_deliveries WHERE job_id=?",(row["id"],)).fetchone() if "private_mailbox_deliveries" in tables else None
        return dict(row),dict(sent) if sent else None

def diagnose(number):
    if os.environ.get("AGENT_OS_DEMO")=="1":
        return {"stage":"demo_disabled"}
    if type(number) is not int or number<=0:
        raise ValueError("Positive issue number required")
    data=config.read()
    if config.inspect(data["repo"],data["return_enabled"])!=data:
        return {"stage":"binding_changed"}
    endpoint=f"repos/{data['repo']}/issues/{number}"
    issue=m.gh_json(endpoint)
    if type(issue.get("id")) is not int or issue.get("number")!=number or issue.get("user",{}).get("id")!=data["author"] or issue.get("pull_request") or not (issue.get("title") or "").startswith("[Agent OS] ") or not (issue.get("body") or "").strip():
        return {"stage":"issue_ineligible"}
    row,sent=local_state(data,issue)
    if not row:
        return {"stage":"awaiting_import" if issue.get("state")=="open" else "issue_closed"}
    if row["source"]!=f"github:{data['repo'].lower()}#{number}" or row["external"] or row["engine"]!="analysis" or row["prompt"]!=(issue.get("title") or "")+"\n"+(issue.get("body") or ""):
        return {"stage":"request_changed"}
    if row["state"]!="review":
        return {"stage":"local_"+row["state"]}
    result=row["output"]
    if row["provider"]!="ollama" or not isinstance(result,str) or not result.strip():
        return {"stage":"invalid_local_result"}
    if not sent:
        if issue.get("state")!="open":
            return {"stage":"issue_closed"}
        return {"stage":"awaiting_owner_release" if data["return_enabled"] else "return_disabled"}
    # Reconstruct the exact approved comment, not merely the marker.
    fingerprint,body=delivery.format_result(row)
    if fingerprint!=sent["fingerprint"]:
        return {"stage":"local_receipt_mismatch"}
    comment=m.gh_json(f"repos/{data['repo']}/issues/comments/{sent['comment_id']}")
    if comment.get("id")!=sent["comment_id"] or comment.get("user",{}).get("id")!=data["author"] or comment.get("body")!=body or comment.get("issue_url")!=f"https://api.github.com/{endpoint}":
        return {"stage":"remote_receipt_mismatch"}
    return {"stage":"round_trip_verified","comment_id":sent["comment_id"]}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--issue",required=True,type=int)
    args=parser.parse_args()
    try:
        report=diagnose(args.issue)
    except Exception:
        report={"stage":"verification_blocked"}
    # Only stage and numeric comment ID; never print task contents, results or secrets.
    print(json.dumps(report))
    return 0 if report["stage"]=="round_trip_verified" else 2

if __name__=="__main__":
    raise SystemExit(main())
