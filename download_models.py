"""Download only local inference weights and tokenizer data, never remote model code."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import sys
import time
from urllib.request import Request, urlopen
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent / "models"
MODELS = {
    "reader": ("onnx-community/roberta-base-squad2-ONNX", ["tokenizer.json", "onnx/model_quantized.onnx"]),
    "embed": ("Xenova/all-MiniLM-L6-v2", ["tokenizer.json", "onnx/model_quantized.onnx"]),
    "rank": ("Xenova/ms-marco-MiniLM-L-6-v2", ["tokenizer.json", "onnx/model_quantized.onnx"]),
    "speech": ("Systran/faster-whisper-tiny.en", ["config.json", "model.bin", "tokenizer.json", "vocabulary.txt"]),
    "writer": ("onnx-community/Qwen2.5-0.5B-Instruct", ["tokenizer.json", "onnx/model_q4.onnx", "config.json"]),
}


REVISIONS = {
    "reader": "6d1aeed784b6386659454d3be72de76fad8b73db",
    "embed": "751bff37182d3f1213fa05d7196b954e230abad9",
    "rank": "a09144355adeed5f58c8ed011d209bf8ee5a1fec",
    "speech": "0d3d19a32d3338f10357c0889762bd8d64bbdeba",
    "writer": "22942cb7d7ba4cc81bb4673549ca4d4614469b5e",
}


def read_url(url):
    return urlopen(Request(url, headers={"User-Agent": "LocalStudySearch/1.0"}), timeout=120)


def file_digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def fetch(name):
    repo, files = MODELS[name]
    folder = ROOT / name
    folder.mkdir(parents=True, exist_ok=True)
    with read_url(f"https://huggingface.co/api/models/{repo}/revision/{REVISIONS[name]}?blobs=true") as r:
        info = json.load(r)
    by_name = {f["rfilename"]: f for f in info["siblings"]}
    if info["sha"] != REVISIONS[name]:
        raise ValueError("Unexpected model revision")
    print(name,info["sha"],flush=True)
    for file in files:
        entry = by_name[file]
        size = entry.get("size")
        digest = entry.get("lfs", {}).get("sha256")
        target = folder / Path(file).name
        if target.exists() and target.stat().st_size == size and (not digest or file_digest(target) == digest):
            continue
        tmp = target.with_suffix(".part")
        for attempt in range(3):
            try:
                with read_url(f"https://huggingface.co/{repo}/resolve/{info['sha']}/{quote(file)}?download=true") as response, tmp.open("wb") as out:
                    h = hashlib.sha256()
                    while block := response.read(1024 * 1024):
                        out.write(block)
                        h.update(block)
                if (size and tmp.stat().st_size != size) or (digest and h.hexdigest() != digest):
                    raise ValueError("Downloaded model failed integrity verification")
                tmp.replace(target)
                print(name, file, target.stat().st_size, flush=True)
                break
            except Exception as err:
                print(name, file, type(err).__name__, str(err)[:100], flush=True)
                if attempt == 2:
                    raise
                time.sleep(2)
    (folder / "revision.txt").write_text(info["sha"], encoding="ascii")


if __name__ == "__main__":
    with ThreadPoolExecutor(3) as pool:
        tasks = {n: pool.submit(fetch, n) for n in sys.argv[1:] or list(MODELS)}
    for name, job in tasks.items():
        if job.exception():
            print(name, type(job.exception()).__name__, str(job.exception())[:140])
    sys.exit(int(any(j.exception() for j in tasks.values())))
