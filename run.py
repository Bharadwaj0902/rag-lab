"""Double-click launchers start or reuse one local server."""
import sys
import webbrowser
import time
import threading
import json
from urllib.request import urlopen
import uvicorn

HOST = "127.0.0.1"
PORT = 8794
BASE = f"http://{HOST}:{PORT}"


def ready():
    try:
        with urlopen(BASE + "/health", timeout=.4) as response:
            return json.load(response).get("app") == "rag-lab"
    except (OSError, ValueError):
        return False


def launch():
    for _ in range(480):
        if ready():
            webbrowser.open(BASE + "/" + mode)
            return
        time.sleep(.25)


if __name__ == "__main__":
    mode = "lecturelens" if "lecturelens" in sys.argv else "gitcontext"
    if "--check" in sys.argv:
        from fastapi.testclient import TestClient
        from app import app
        with TestClient(app,base_url=BASE,headers={"X-Local":"1"}) as client:
            client.get("/"+mode).raise_for_status()
            project = client.post("/api/"+mode+"/open").raise_for_status().json()
            print(mode,project["name"],project["count"],"passages")
    elif ready():
        launch()
    else:
        print("Opening " + BASE + "/" + mode + "  |  Keep this window open. Press Ctrl+C to stop.")
        threading.Thread(target=launch,daemon=True).start()
        uvicorn.run("app:app",host=HOST,port=PORT,access_log=False)
