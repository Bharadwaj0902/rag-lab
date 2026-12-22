"""Per-page PDF extraction and timestamped, local English ASR."""
from pathlib import Path
import re
from functools import lru_cache
from pypdf import PdfReader
from engine import Passage, Index
from inference import ROOT

ALLOWED = {".mp4", ".webm", ".mp3", ".wav", ".m4a", ".pdf"}


@lru_cache(maxsize=1)
def speech():
    from faster_whisper import WhisperModel
    return WhisperModel(str(ROOT/"models"/"speech"), device="cpu", compute_type="int8",
                        cpu_threads=4, local_files_only=True)


def blocks(text, limit=850):
    text = " ".join(text.split())
    while len(text) > limit:
        cut = text.rfind(". ", 0, limit)
        if cut < limit // 2:
            cut = text.rfind(" ", 0, limit)
        cut = cut + 1 if cut > 0 else limit
        yield text[:cut].strip()
        text = text[cut:].strip()
    if text:
        yield text


def pdf_pages(path, url):
    with path.open("rb") as stream:
        pdf = PdfReader(stream)
        if pdf.is_encrypted or len(pdf.pages) > 250:
            raise ValueError("Use an unlocked PDF with at most 250 pages.")
        for n, page in enumerate(pdf.pages, 1):
            text = page.extract_text() or ""
            for chunk in blocks(text):
                yield Passage(path.name, "pdf", chunk, page=n, url=f"{url}#page={n}")


def transcript(path, url):
    import av
    with av.open(str(path)) as container:
        if not container.streams.audio:
            raise ValueError("Choose a recording with an audio track.")
        if not container.duration or container.duration > 60*60*av.time_base:
            raise ValueError("Use a recording with a known duration of at most one hour.")
    segments, _ = speech().transcribe(str(path), language="en", word_timestamps=True,
                                      vad_filter=True, beam_size=3, condition_on_previous_text=False)
    first, end, words = 0., 0., []
    for seg in segments:
        text = seg.text.strip()
        if not text:
            continue
        if words and (seg.start - end > 2.25 or seg.end - first > 30):
            yield Passage(path.name, "video", " ".join(words), start=first, end=end, url=url)
            words = []
        if not words:
            first = float(seg.start)
        words.append(text)
        end = float(seg.end)
    if words:
        yield Passage(path.name, "video", " ".join(words), start=first, end=end, url=url)


def build(paths, name="My course"):
    items, media = [], {}
    for i, source in enumerate(paths):
        path = Path(source)
        if path.suffix.lower() not in ALLOWED:
            raise ValueError("Select a PDF, MP4, WebM, MP3, M4A or WAV file.")
        media[str(i)] = path
        start = len(items)
        loader = pdf_pages if path.suffix.lower() == ".pdf" else transcript
        for chunk in loader(path, f"/media/{i}"):
            items.append(chunk)
            if len(items) > 1500:
                raise ValueError("This collection is too large. Try fewer files.")
        if len(items) == start:
            raise ValueError(f"No readable text or speech in {path.name}. Scans need OCR first.")
    index = Index(items, name, lecture=True)
    index.media = media
    return index


def demo():
    base = ROOT / "examples"
    return build([base / "Study notes.pdf", base / "Neural networks.mp4"], "Neural networks · Sample course")
