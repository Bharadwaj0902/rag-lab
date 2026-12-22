"""Single-user loopback application. Each workspace has its own index."""
from pathlib import Path
import logging
import re
from tempfile import TemporaryDirectory
from threading import RLock
from typing import Literal
from fastapi import FastAPI, File, HTTPException, UploadFile, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import gitcontext
import lecturelens
from inference import ROOT

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=ROOT/"static"), name="static")
Mode = Literal["gitcontext", "lecturelens"]
lock = RLock()
current = {}
samples = {}
uploads = None


@app.middleware("http")
async def protect(request: Request, call_next):
    host = request.headers.get("host","")
    if not re.fullmatch(r"(localhost|127\.0\.0\.1)(:\d+)?", host):
        return JSONResponse({"detail":"Use localhost."}, status_code=403)
    if request.method == "POST" and (request.headers.get("x-local") != "1" or
            request.headers.get("origin", "http://"+host) != "http://"+host):
        return JSONResponse({"detail":"Open this app locally."}, status_code=403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'; base-uri 'none'"
    return response


@app.exception_handler(ValueError)
async def invalid(request, exc):
    return JSONResponse({"detail":str(exc)[:240]},status_code=400)


@app.get("/")
def home():
    return RedirectResponse("/gitcontext")


@app.get("/health")
def health():
    return {"app":"rag-lab","ready":True}


@app.get("/media/{key}")
def media(key: str):
    with lock:
        path = getattr(current.get("lecturelens"), "media", {}).get(key)
        if not path:
            raise HTTPException(404)
        return FileResponse(path)


def get_sample(mode):
    if mode not in samples:
        samples[mode] = (gitcontext if mode=="gitcontext" else lecturelens).demo()
    return samples[mode]


def describe(mode):
    idx = current[mode]
    return dict(name=idx.name, demo=idx is samples.get(mode), count=len(idx.items),
                files=list(dict.fromkeys(p.path for p in idx.items)),
                commit=idx.items[0].commit, commits=len({p.commit for p in idx.items if p.commit}))


@app.post("/api/{mode}/open")
def open_project(mode: Mode, reset: bool = False):
    global uploads
    with lock:
        if reset or mode not in current:
            current[mode] = get_sample(mode)
            if mode=="lecturelens" and uploads:
                uploads.cleanup()
                uploads = None
        return describe(mode)


class Repo(BaseModel):
    path: str


@app.post("/api/gitcontext/index")
def repository(req: Repo):
    with lock:
        try:
            current["gitcontext"] = gitcontext.build(req.path)
        except (OSError,gitcontext.subprocess.SubprocessError) as exc:
            raise ValueError("Unable to read this repository. Check Git, the path and your connection.") from exc
        return describe("gitcontext")


@app.post("/api/lecturelens/index")
def course(files: list[UploadFile] = File(...)):
    global uploads
    if len(files)>12:
        raise ValueError("Choose up to 12 files.")
    with lock:
        folder = TemporaryDirectory(ignore_cleanup_errors=True)
        paths, size = [], 0
        try:
            for i,file in enumerate(files):
                name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", file.filename or "").strip(" .")
                if Path(name).suffix.lower() not in lecturelens.ALLOWED or len(name)>120:
                    raise ValueError("Check the file type and length of the filename.")
                path = Path(folder.name)/str(i)/name
                if path.is_reserved():
                    raise ValueError("Rename the file and try again.")
                path.parent.mkdir()
                with path.open("wb") as stream:
                    while buf := file.file.read(1024*1024):
                        size += len(buf)
                        if size > 300*1024*1024:
                            raise ValueError("Choose up to 300 MB of material at once.")
                        stream.write(buf)
                paths.append(path)
            new = lecturelens.build(paths)
        except ValueError:
            folder.cleanup()
            raise
        except Exception as exc:
            folder.cleanup()
            logging.exception("Indexing failed")
            raise ValueError("Could not extract text or audio. Check that each file plays or opens.") from exc
        if uploads:
            uploads.cleanup()
        current["lecturelens"] = new
        uploads = folder
        return describe("lecturelens")


class Query(BaseModel):
    question: str
    generate: bool = False


@app.post("/api/{mode}/ask")
def ask(mode: Mode, req: Query):
    with lock:
        if mode not in current:
            raise ValueError("Open a project before asking a question.")
        return current[mode].ask(req.question, req.generate)


@app.get("/{mode}")
def interface(mode: Mode):
    return FileResponse(ROOT/"static"/"index.html")
