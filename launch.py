"""Run dashboard and one worker in the foreground; stop both on exit."""
import os
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE=Path(__file__).resolve().parent
URL="http://127.0.0.1:8765"
OPENER=urllib.request.build_opener(urllib.request.ProxyHandler({}))

def ready():
    try:
        with OPENER.open(URL,timeout=1) as r:
            return r.status==200
    except OSError:
        return False

def main():
    import provider_config
    provider_config.load()
    import mailbox_config
    try:
        mailbox_config.load()
    except Exception:
        raise SystemExit("Mailbox preflight failed. Run mailbox_config.py --check.") from None
    if ready():
        raise SystemExit("Port 8765 is already serving HTTP; stop existing instance first.")
    processes=[]
    def interrupt(*_):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM,interrupt)
    try:
        dashboard=subprocess.Popen([sys.executable,"agent_os.py"],cwd=HERE)
        processes.append(dashboard)
        for _ in range(50):
            if dashboard.poll() is not None:
                raise RuntimeError("Dashboard failed to start")
            if ready():
                break
            time.sleep(.2)
        else:
            raise RuntimeError("Dashboard startup timed out")
        worker=subprocess.Popen([sys.executable,"orchestrator.py"],cwd=HERE)
        processes.append(worker)
        print("Agent OS: "+URL+" — Ctrl+C stops both processes",flush=True)
        while all(p.poll() is None for p in processes):
            time.sleep(.5)
        raise RuntimeError("A service exited; inspect terminal output")
    except KeyboardInterrupt:
        pass
    finally:
        for p in reversed(processes):
            if p.poll() is None:
                p.terminate()
        for p in reversed(processes):
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()

if __name__=="__main__":
    main()
