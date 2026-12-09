"""Daily public research collection and local report; no model inference."""
import fcntl
import json
import os
import sqlite3
import tempfile
from datetime import datetime, timezone

from research_collect import STATE, collect, store
from research_digest import select

def write_json(path, value):
    fd, temp = tempfile.mkstemp(prefix=".report-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(value, file, ensure_ascii=False, indent=2)
            file.write("\n")
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)

def main():
    os.umask(0o077)
    directory = STATE / "research-reports"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (directory / ".daily.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("Research collection already running")
            return 0
        rows, health = collect(days=7)
        new, changed = store(rows)
        path = (STATE / "research.sqlite").resolve()
        with sqlite3.connect(path.as_uri()+"?mode=ro", uri=True) as db:
            archive = [json.loads(p) for (p,) in db.execute("SELECT payload FROM records")]
        now = datetime.now(timezone.utc)
        selected = select(archive, days=7, limit=12, now=now)
        ok = sum(x["status"]=="ok" for x in health)
        report = {
            "generated_at": now.isoformat(),
            "status": "ok" if ok==len(health) and ok else "partial" if ok else "failed",
            "source_health": health,
            "retrieved_count": len(rows),
            "new_count": new,
            "changed_count": changed,
            "archive_count": len(archive),
            "selected_count": len(selected),
            "interpretation": "Relevance shortlist from stored public metadata, not scientific validation or proof of novelty. A failed source may leave older records in the shortlist.",
            "items": [{k:r[k] for k in ("id","title","date","kind","topic","relevance","source_links","evidence_status")} for r in selected],
        }
        write_json(directory / (now.strftime("%Y-%m-%dT%H%M%SZ")+".json"), report)
        write_json(directory / "latest.json", report)
        print(json.dumps({k:v for k,v in report.items() if k not in ("items","interpretation")}, ensure_ascii=False))
        return 0 if report["status"]=="ok" else 1 if ok else 2

if __name__=="__main__":
    raise SystemExit(main())
