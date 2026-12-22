# RAG Lab · GitContext & LectureLens

[![Tests](https://github.com/Bharadwaj0902/rag-lab/actions/workflows/tests.yml/badge.svg)](https://github.com/Bharadwaj0902/rag-lab/actions/workflows/tests.yml)

Search a Git repository or an English lecture with a local retrieval-augmented generation (RAG) pipeline. Inspect the exact source behind an answer, down to its commit or playback time.

Both apps use the same Python environment and local models. Each app has its own index and question history.

| App | Start with a question | What to check |
| --- | --- | --- |
| [GitContext](Start%20GitContext.cmd) | Why was reserve_seat changed? | Open the commit message about duplicate bookings. |
| [LectureLens](Start%20LectureLens.cmd) | Where did the professor explain backpropagation? | Click **Play from 00:30** to jump to the lesson. |

## Quick start

Install Git and Python 3.12, then clone the project. The first setup downloads the speech, retrieval, reading and generation models from Hugging Face. No API key is required.

```sh
git clone https://github.com/Bharadwaj0902/rag-lab.git
cd rag-lab
python -m venv .venv
```

Activate the virtual environment with `.venv\Scripts\Activate.ps1` on Windows or `source .venv/bin/activate` on Linux and macOS.

```sh
python -m pip install -r requirements.txt
python download_models.py
python run.py gitcontext
```

Use `python run.py lecturelens` to open the course view directly. On Windows you can also double-click either launcher in File Explorer after setup. Leave its command window open while you work. Switch apps at the top of the page. If the browser doesn’t open, visit [GitContext](http://127.0.0.1:8794/gitcontext) or [LectureLens](http://127.0.0.1:8794/lecturelens) once the server starts. Press **Ctrl+C** in the command window to stop both.

Source excerpts are the default. **Include AI summary** adds an optional local draft above the evidence. Check that draft against the cited text. The model may omit qualifications or misread code. The first draft takes longer while the model loads.

## GitContext

![GitContext workspace](previews/GitContext.png)

Choose **Open repository**. Paste the folder that contains `.git` or enter a public URL such as `https://github.com/octocat/Hello-World`. Use a trusted local repository. Local indexing uses committed objects at HEAD. Uncommitted work is excluded. The GitHub option needs a connection and reads a shallow clone in a temporary folder. It never pushes changes.

- Ask for a symbol, paste an error in double quotes or describe an operation in plain English. After a matching function, try “Why was this function changed?” The app substitutes the last matched symbol when available.
- Source results identify the file, starting line of the passage and snapshot commit. History results show the message and its commit ID. Public repositories link to GitHub. For a local folder, use the displayed path and commit in your editor.
- Python uses the standard AST. JavaScript, TypeScript, TSX, Java, C, C++, Go and Rust use Tree-sitter. Oversized declarations have bounded line windows. Other supported text uses headings or line windows. Excluded paths include common dependency folders, binaries and many secret filenames.
- Limits include 500 eligible files, 10 MB of source, 180 KB per file and 2,400 code passages. Up to 60 recent commit messages are matched against paths still present at HEAD. The combined cap is 3,200 passages. This is a search of snapshots and messages. Renames, deleted files and full patch history can be missed.

## LectureLens

![LectureLens showing timestamped evidence](previews/LectureLens.png)

Choose **Add materials** and select your notes and recordings together. Restoring the sample or importing a new collection replaces the previous index. Click a page link to open the PDF in a new tab, or a play button to jump to a recording. Some PDF viewers ignore page anchors, so every link also shows a page number.

- Text PDFs preserve one-based page numbers. Scans need OCR first. English Whisper transcription keeps segment start and end times. Clicking a timestamp starts playback a quarter second early to preserve the first word.
- Supported inputs include PDF, MP4, WebM, M4A, WAV and MP3. Use a browser-compatible codec for playback. The app accepts up to 12 files and 300 MB per collection, 250 pages per PDF, 60 minutes per recording and 1,500 passages. A full lecture can take several minutes to process on the CPU.
- For weak evidence, the app returns “This wasn’t covered in your material.” This is a conservative search decision. It can miss a differently worded explanation or an imperfect transcription. Try the instructor’s terminology.

## What happens to my data?

One server listens on the computer’s loopback interface. It serves one user and shares the active collections across tabs. Keep it local and use trusted files. Indexes live in memory and reset on restart. Uploaded files use a temporary directory, cleaned on replacement or normal exit. The demo repository lives under the ignored `data/` directory. No account or paid API key is required.

Model downloads, loading a public GitHub URL and following an external citation need internet access. Searches, transcription and draft generation use local inference. File filters and redaction reduce accidental exposure but cannot detect every secret.

## Retrieval pipeline

1. Parse a Git tree, PDF pages or speech segments into source-bound passages.
2. Encode them with [MiniLM](https://huggingface.co/Xenova/all-MiniLM-L6-v2) and store the text, provenance and 384-dimensional vectors in local in-memory Qdrant. Build a BM25 index over words and identifier parts.
3. Merge lexical and vector rankings with reciprocal rank fusion. Rerank candidates with a [cross-encoder](https://huggingface.co/Xenova/ms-marco-MiniLM-L-6-v2). GitContext boosts matching symbols, quoted strings and relevant history.
4. LectureLens uses [Whisper tiny.en](https://huggingface.co/Systran/faster-whisper-tiny.en) for transcripts and a [RoBERTa reader](https://huggingface.co/onnx-community/roberta-base-squad2-ONNX) to help distinguish supported questions from near misses.
5. Return the excerpt and deterministic source metadata. If selected, [Qwen2.5 0.5B Instruct](https://huggingface.co/onnx-community/Qwen2.5-0.5B-Instruct) drafts a brief answer from that excerpt.

## Evaluation on this computer

These are development checks. I used questions from both sets to refine retrieval and refusal thresholds. The results describe the bundled examples and the local SeatQueue snapshot. Use an independent set before estimating performance on other repositories or courses.

| Input | Top-five hits | Correct top citations | Excerpts with required facts | Median query |
| --- | ---: | ---: | ---: | ---: |
| GitContext · workshop | 12/12 | 12/12 | 12/12 | 155 ms |
| GitContext · SeatQueue | 5/5 | 5/5 | 5/5 | 1,021 ms |
| GitContext · workshop paraphrases | 6/6 | 5/6 | 5/6 | 155 ms |
| LectureLens · covered questions | 12/12 | 12/12 | 12/12 | 85 ms |
| LectureLens · covered paraphrases | 4/6 | 4/6 | 4/6 | 110 ms |

- **GitContext** ranked the target file in the top five on 23 of 23 prompts. It correctly answered 22 using a cited excerpt. It abstained on the question about trying to book a place a second time. Searching for `reserve_seat` is more precise.
- **LectureLens** returned the right page or video timestamp on 16 of 18 covered prompts. It declined all 14 unsupported prompts across both sets. It missed two indirect questions about the direction of derivatives and the signal to stop fitting. Asking about backpropagation or early stopping directly works.
- The extra set initially yielded two correct refusals out of six near misses. After adding the answerability check, that rose to six out of six on the same examples. These are tuned cases.
- **Scoring** uses expected file names, PDF pages or video chapter starts within one second. An excerpt must also contain the required phrases. Git Recall@5 uses the first five distinct ranked paths even when no answer is returned. Course hits count only displayed evidence. Timing includes warm retrieval and excerpt selection. It excludes indexing, browser rendering and optional generation. AI summaries were smoke-tested separately and are not included in the accuracy figures.

[Timing and scoring details](RESULTS.md) · [Main prompts and results](results.json) · [Paraphrases and misses](paraphrase-results.json) · [Answer checks](benchmark.py) · [Additional checks](paraphrases.py)

The automated tests cover parsing, search, provenance, unsupported questions, input validation and media range requests. Browser tests exercise repository switching, a follow-up about the previous function, PDF upload, timestamp seeking, a phone-size viewport and local generation. The optional browser tests use only the bundled examples.

## Reproduce the tests

GitHub Actions runs the unit and integration suite on Linux with Python 3.12. It downloads the four models required by the tests. The optional summary generator is tested separately in the browser. For the pinned Windows environment, start PowerShell in the repository root.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe download_models.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe benchmark.py --generate
.\.venv\Scripts\python.exe paraphrases.py
```

Use `benchmark.py --generate --seatqueue ../seatqueue` to include the optional adjacent Java project. Running a benchmark replaces its results files. The fixtures include the PDF and video. The first GitContext session builds a small synthetic repository with three real commits. Rebuilding the media via `fixtures.py` additionally needs Windows Speech with Microsoft Zira Desktop and Segoe UI.

Optional browser checks use Node.js, Playwright and Microsoft Edge. With the Playwright package available to Node, run `.\.venv\Scripts\python.exe tests/serve.py`. The runner starts a temporary server on port 18794, exercises real browser interactions, refreshes the screenshots and shuts down. `probe.py` prints raw rank diagnostics for the included examples.
