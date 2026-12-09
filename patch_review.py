"""Independent, fail-closed review of submitted documentation patches.

This validates a candidate patch, NOT a claim about the agent's actual worktree.
No generated code or shell commands are executed. No files are modified.
"""
import hashlib
import re
from pathlib import Path

MARKER="--- UNTRUSTED REVIEW DIFF ---"
MAX_PATCH=200_000
MAX_FILES=12
PATH=re.compile(r"(?:README\.md|docs/[A-Za-z0-9][A-Za-z0-9_.-]*(?:/[A-Za-z0-9][A-Za-z0-9_.-]*)*\.md)\Z")
HUNK=re.compile(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(?: .*)?\Z")

def fail(message):
    raise ValueError(message)

def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def allowed(path):
    return bool(PATH.fullmatch(path)) and not any(p in (".","..") for p in path.split("/"))

def header(line,prefix):
    if not line.startswith(prefix):
        fail("Missing unified diff header")
    path=line[len(prefix):].split("\t",1)[0].rstrip("\n")
    if not allowed(path):
        fail("Path is outside the initial documentation-only review scope")
    return path

def review(root,output):
    if output.count(MARKER)!=1:
        fail("Exactly one candidate diff marker required")
    patch=output.split(MARKER,1)[1].strip("\n")
    if not patch or len(patch.encode("utf-8"))>MAX_PATCH:
        fail("Empty or oversized candidate patch")
    # Keep line endings, reject ambiguous control characters and no-newline markers.
    if "\r" in patch or "\x00" in patch:
        fail("Unsupported control characters in patch")
    lines=(patch+"\n").splitlines(keepends=True)
    root=Path(root).resolve()
    i=0
    files=[]
    seen=set()
    while i<len(lines):
        if not lines[i].startswith("diff "):
            fail("Unexpected content outside file diff")
        i+=1
        if i+1>=len(lines):
            fail("Truncated file header")
        path=header(lines[i],"--- /input/")
        dest=header(lines[i+1],"+++ /work/project/")
        i+=2
        if path!=dest or path in seen or len(files)>=MAX_FILES:
            fail("Rename, repeated path or excessive file count")
        seen.add(path)
        source=root/path
        if source.resolve()!=source or not source.is_file():
            fail("Only existing, regular snapshot files are supported")
        raw=source.read_bytes()
        if len(raw)>MAX_PATCH:
            fail("Baseline file too large")
        try:
            original=raw.decode("utf-8")
        except UnicodeDecodeError:
            fail("Baseline is not UTF-8")
        if "\r" in original or not original.endswith("\n"):
            fail("Baseline must have LF line endings and a final newline")
        old=original.splitlines(keepends=True)
        candidate=[]
        cursor=0
        hunks=0
        while i<len(lines) and not lines[i].startswith("diff "):
            m=HUNK.fullmatch(lines[i].rstrip("\n"))
            if not m:
                fail("Invalid or unsupported hunk header")
            old_start,old_count,new_start,new_count=(int(m[1]),int(m[2] or 1),int(m[3]),int(m[4] or 1))
            i+=1
            index=old_start-1 if old_count else old_start
            if index<cursor or index>len(old):
                fail("Hunk position outside baseline")
            candidate.extend(old[cursor:index])
            cursor=index
            if (new_start-1 if new_count else new_start)!=len(candidate):
                fail("Candidate hunk position mismatch")
            used_old=used_new=0
            while used_old<old_count or used_new<new_count:
                if i>=len(lines):
                    fail("Truncated hunk")
                line=lines[i]
                i+=1
                kind=line[0]
                value=line[1:]
                if kind not in (" ","-","+"):
                    fail("Unsupported hunk line")
                if kind in (" ","-"):
                    if cursor>=len(old) or old[cursor]!=value:
                        fail("Baseline context mismatch")
                    cursor+=1
                    used_old+=1
                if kind in (" ","+"):
                    candidate.append(value)
                    used_new+=1
                if used_old>old_count or used_new>new_count:
                    fail("Hunk count mismatch")
            hunks+=1
        if not hunks:
            fail("No textual change")
        candidate.extend(old[cursor:])
        updated="".join(candidate)
        if updated==original or not updated.endswith("\n"):
            fail("No change or unsupported final newline")
        if len(updated.encode("utf-8"))>MAX_PATCH:
            fail("Candidate exceeds size limit")
        files.append({"path":path,"before_sha256":sha(original),"after_sha256":sha(updated),"hunks":hunks})
    return {"status":"candidate_validated","scope":"existing documentation only","patch_sha256":sha(patch+"\n"),"files":files,
            "limitations":"Textual reconstruction only; correctness and contents require owner review. No code execution or application."}
