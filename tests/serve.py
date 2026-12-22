"""Run Playwright against an isolated local instance and stop it even on failure."""
from pathlib import Path
import subprocess
import sys
import threading
import time

import uvicorn

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
server = uvicorn.Server(uvicorn.Config("app:app",host="127.0.0.1",port=18794,access_log=False))
thread = threading.Thread(target=server.run,daemon=True)
thread.start()
try:
    for _ in range(600):
        if server.started:
            break
        if not thread.is_alive():
            raise RuntimeError("Test server exited.")
        time.sleep(.2)
    if not server.started:
        raise TimeoutError("Test server did not start.")
    subprocess.run(["node", "tests/browser.cjs"],cwd=root,check=True,timeout=240)
finally:
    server.should_exit = True
    thread.join(timeout=15)
