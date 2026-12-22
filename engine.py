"""Local hybrid retrieval and citation-bound answers shared by both apps."""
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
import math
import re
import time
import numpy as np
from qdrant_client import QdrantClient, models
from inference import infer, summarize, evidence_margin


@dataclass(frozen=True)
class Passage:
    path: str
    kind: str
    text: str
    symbol: str = ""
    commit: str = ""
    line: int = 0
    page: int = 0
    start: float = 0
    end: float = 0
    url: str = ""

    def document(self):
        return " ".join((self.path, self.symbol, self.text)).strip()


def terms(text):
    for part in re.findall(r"\w+", text):
        yield part.lower()
        pieces = re.sub(r"(?<=[a-z])(?=[A-Z])", "_", part).lower().split("_")
        if len(pieces) > 1:
            yield from filter(None, pieces)


class Keywords:
    def __init__(self, docs):
        self.postings = defaultdict(list)
        self.lengths = []
        for i, doc in enumerate(docs):
            counts = Counter(terms(doc))
            self.lengths.append(counts.total())
            for t, n in counts.items():
                self.postings[t].append((i, n))
        self.average = max(1, sum(self.lengths) / len(docs))

    def search(self, query):
        scores = Counter()
        for t in set(terms(query)):
            matches = self.postings.get(t, ())
            idf = math.log((len(self.lengths) + 1) / (len(matches) + 0.5))
            for i, count in matches:
                size = self.lengths[i] / self.average
                scores[i] += idf * count * 2.5 / (count + 1.5 * (0.25 + 0.75 * size))
        return [i for i, _ in scores.most_common(30)]


UNCOVERED = "This wasn’t covered in your material."
NO_SOURCE = "I couldn’t find supporting evidence in this repository."
NO_HISTORY = "I couldn’t find a documented reason in the indexed commits."


def subject(q):
    """Separate the topic from a question about where the speaker discussed it."""
    return re.sub(r"(?i)^where (?:did|does) (?:the )?(?:professor|teacher|instructor|lecturer|we|you) "
                  r"(?:explain|cover|introduce|mention|discuss|talk about) ", "", q).strip(" ?")


def supported(q, text, logit, cosine):
    # Matching the whole topic handles ASR word splits and location questions.
    compact = re.sub(r"[\W_]+", "", text.lower())
    words = {w for w in terms(subject(q)) if len(w)>2} - set(
        "the when why what from where how does did about are for can should with explain use this".split())
    hits = [w for w in words if w in compact]
    if words and len(hits) == len(words) and cosine >= .35:
        return True
    # Require a strong pair score, or independent evidence for an answer span.
    # An incidental match on the topic alone can be misleading.
    if logit >= 1.0 and (cosine >= .24 or len(hits) >= 2):
        return True
    if cosine < .20:
        return False
    margin = evidence_margin(q, text)
    if margin >= 3 and cosine >= .30:
        return True
    # A weak lexical match is common for open, paraphrased questions.
    # Stay conservative on yes/no, attribution and numerical questions.
    open_prompt = re.match(r"^(what|which|how|when|where|why)\b", q, re.I)
    specific = re.search(r"\b(how many|how much|number|date|percentage|score|value|year)\b", q, re.I)
    return bool(open_prompt and not specific and margin >= -2 and cosine >= .35 and hits)


def history_query(question):
    return bool(re.search(r"\b(commit[s]?|history|changed?|introduced|added|removed|fixed|revision|updated)\b", question, re.I))


def excerpt(p, question):
    if p.kind == "pdf" and len(p.text) < 750:
        return p.text
    if p.kind in ("pdf", "video", "readme", "history"):
        sentences = re.split(r"(?<=[.!?])\s+", p.text)
        n = 3
    else:
        sentences = p.text.splitlines()
        n = 9
    if len(sentences) <= n:
        return p.text.strip()
    wanted = set(terms(question)) - set("i the an a is of how to in do which and what where".split())
    score = [len(wanted.intersection(terms(line))) for line in sentences]
    first = min(len(sentences)-n, max(0, int(np.argmax(score)) - 1))
    return ("\n" if p.kind == "code" else " ").join(sentences[first:first+n]).strip()


class Index:
    def __init__(self, passages, name, lecture=False):
        if not passages:
            raise ValueError("No searchable text was found in these files.")
        self.items = list(passages)
        self.name = name
        self.lecture = lecture
        self.docs = [p.document() for p in self.items]
        self.keywords = Keywords(self.docs)
        self.db = QdrantClient(location=":memory:")
        self.db.create_collection("passages", vectors_config=models.VectorParams(
            size=384, distance=models.Distance.COSINE))
        for start in range(0, len(self.items), 64):
            vecs = infer(self.docs[start:start+64])
            points = [models.PointStruct(id=i, vector=v.tolist(), payload=asdict(self.items[i]))
                      for i, v in enumerate(vecs, start)]
            self.db.upsert("passages", points=points)

    def rank(self, q):
        if self.lecture:
            q = subject(q) or q
        vec = infer([q])[0]
        dense = {h.id: float(h.score) for h in self.db.query_points(
            "passages", query=vec.tolist(), limit=30, with_payload=False).points}
        lexical = self.keywords.search(q)
        fusion = Counter()
        for order in [dense, lexical]:
            for pos, idx in enumerate(order):
                fusion[idx] += 1 / (20 + pos)
        # Keep leaders of both lists even if they occur in only one list.
        candidates = list(dict.fromkeys([*lexical[:4], *list(dense)[:4],
                                         *(i for i, _ in fusion.most_common(14))]))
        pairs = [(q, self.docs[i]) for i in candidates]
        logits = infer(pairs, "rank")
        history = not self.lecture and history_query(q)
        ranked = []
        for i, logit in zip(candidates, logits):
            p = self.items[i]
            sem = dense.get(i, 0.0)
            score = float(logit) + 1.5 * sem + 14 * fusion[i]
            if not self.lecture:
                if p.kind == "history":
                    score += 7 if history else -3
                if p.symbol and p.symbol.lower() in q.lower():
                    score += 5
                if any(s.lower() in p.text.lower() for s in re.findall(r'["“]([^"”]{3,})["”]', q)):
                    score += 5
            ranked.append((score, i, round(float(logit), 3), round(sem, 3)))
        return sorted(ranked, reverse=True)

    def ask(self, question, generate=False):
        q = question.strip()
        if not 1 <= len(q) <= 400:
            raise ValueError("Enter a question of 1–400 characters.")
        start = time.perf_counter()
        ranks = self.rank(q)
        _, idx, logit, cosine = ranks[0]
        p = self.items[idx]
        exact = (p.symbol and p.symbol.lower() in q.lower()) or any(
            s.lower() in p.text.lower() for s in re.findall(r'["“]([^"”]{3,})["”]', q))
        if self.lecture:
            refuse = not supported(q, p.text, logit, cosine)
            reason = UNCOVERED
        else:
            file_match = any(len(t) > 3 and t in set(terms(q)) for t in terms(p.path.split("/")[-1].split(".")[0]))
            separated = len(ranks) > 1 and ranks[0][0] - ranks[1][0] >= 1.5
            semantic = cosine >= .36 or (cosine >= .32 and separated)
            refuse = not (exact or file_match or semantic) and logit < -5.5
            reason = NO_SOURCE
            if history_query(q) and "why" in q.lower():
                reason = NO_HISTORY
                refuse = refuse or p.kind != "history" or not re.search(
                    r"\b(because|prevent|avoid|due to|so|fix|to (?:allow|ensure|stop|keep|support|reduce|handle|improve))\b",
                    p.text, re.I)
        elapsed = lambda: round((time.perf_counter() - start)*1000, 1)
        search_ms = elapsed()
        sources = []
        paths = []
        for _, i, _, _ in ranks:
            source = self.items[i]
            if source.path not in paths:
                paths.append(source.path)
            elif not self.lecture:
                continue
            if len(sources) < 5 and not refuse:
                sources.append(asdict(source))
        answer = reason if refuse else excerpt(p, q)
        draft = ""
        if generate and not refuse:
            prompt = subject(q) if self.lecture else q
            if self.lecture and prompt != q.strip(" ?"):
                prompt = "Explain " + prompt
            draft = summarize(prompt, answer)
        return dict(answer=answer, draft=draft, sources=sources, refused=bool(refuse),
                    files=paths[:5], search_ms=search_ms, total_ms=elapsed(),
                    logit=logit, cosine=cosine)
