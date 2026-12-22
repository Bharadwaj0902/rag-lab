"""Fixed local regression cases. Run with --seatqueue ../seatqueue for the extra Java check."""
import argparse
import statistics
import math
from pathlib import Path
from time import perf_counter
import json
import re
import gitcontext
import lecturelens
from inference import ROOT

GIT = [
    ("Where is login handled?", "accounts.py", ["sign_in", "provider.authenticate"]),
    ("Why was reserve_seat changed?", "seats.py", ["browser retries", "duplicate bookings"]),
    ("Why did export_roster change?", "exports.py", ["column headers", "arrival times"]),
    ('What raises "Workshop full"?', "seats.py", ["ValueError", "capacity"]),
    ("Which function detects a scheduling conflict?", "schedule.py", ["overlaps", "other_end"]),
    ("How are discounts applied?", "billing.py", ["max(0", "amount - discount"]),
    ("How does nearestRoom order the rooms?", "venues.js", ["sort", "distance"]),
    ("Which port is used by default for the development server?", "README.md", ["8050", "DESK_PORT"]),
    ("How does check_in_rate handle zero bookings?", "reports.py", ["if booked else 0"]),
    ("Where is the confirmation email queued?", "email_queue.py", ["enqueue_receipt", "queue.put"]),
    ("Where does do_GET return its status?", "desk.py", ["send_response(204)"]),
    ("Where is the attendance list written to CSV?", "exports.py", ["writerows", "csv.writer"]),
]
JAVA = [
    ('Where is "Use a short alias" raised?', "BookingService.java", ["BAD_REQUEST","Use a short alias"]),
    ("Where is the queue_order index defined?", "schema.sql", ["CREATE INDEX","queue_order"]),
    ("Which test checks concurrentRequestsRespectCapacity?", "BookingTest.java", ["concurrentRequestsRespectCapacity"]),
    ("Where is the @DeleteMapping for bookings?", "WorkshopController.java", ["DeleteMapping","bookingId"]),
    ("Where is the SpringApplication entry point?", "SeatQueue.java", ["SpringApplication.run"]),
]
COURSE = [
    ("Where did the professor explain backpropagation?", "t30", ["chain rule","output layer"]),
    ("What does the loss function measure?", "t0", ["error","target"]),
    ("How does gradient descent update weights?", "t15", ["opposite direction","gradient"]),
    ("When does early stopping end training?", "t45", ["validation loss","improving"]),
    ("How is precision defined?", "p2", ["positive predictions","correct"]),
    ("How is recall defined?", "p2", ["actual positives"]),
    ("How do I standardize a feature?", "p3", ["training mean","standard deviation"]),
    ("Which split do we use to choose settings?", "p1", ["validation split","settings"]),
    ("What is dropout?", "p4", ["switches off","hidden units"]),
    ("What determines the size of a gradient descent step?", "t15", ["learning rate","size"]),
    ("What rule is used for back propagation?", "t30", ["chain rule"]),
    ("When do we restore the best model weights?", "t45", ["restore","at the end"]),
]
OUTSIDE = [
    "What is the capital of France?", "How do I install Docker?", "What is the best learning rate for Adam?",
    "Did the professor cover convolutional neural networks?", "How do transformers compute loss?",
    "Who invented backpropagation?", "What is the exam date?", "What is a confusion matrix?"
]


def reference(p):
    if p["kind"]=="pdf":
        return "p"+str(p["page"])
    if p["kind"]=="video":
        return "t"+str(round(p["start"] / 15)*15)
    return p["path"].split("/")[-1]


def evaluate(index, cases):
    index.ask("Where can I find information?")  # warm up
    rows = []
    for q, expected, words in cases:
        result = index.ask(q)
        sources = result["sources"]
        top = sources[0] if sources else {}
        actual = reference(top) if top else "declined"
        correct = actual == expected
        if correct and expected.startswith("t") and expected[1:].isdigit():
            correct = abs(top["start"] - int(expected[1:])) <= 1
        elif correct and top["commit"]:
            correct = bool(re.fullmatch(r"[0-9a-f]{40,64}", top["commit"]))
            if q.startswith("Why"):
                correct = correct and top["kind"] == "history"
        hit = (expected in [Path(x).name for x in result["files"]]) if not index.lecture else (
            any(reference(p)==expected for p in sources))
        answer_ok = correct and all(x.lower() in result["answer"].lower() for x in words)
        rows.append(dict(question=q, target=expected, top=actual, recall5=hit, citation=correct,
                         answer=answer_ok, ms=result["total_ms"]))
    return rows


def tally(rows, key):
    return f"{sum(x[key] for x in rows)}/{len(rows)}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seatqueue")
    parser.add_argument("--generate",action="store_true")
    args = parser.parse_args()
    groups, details = [], {}
    for name,loader,cases in [
        ("GitContext · workshop", gitcontext.demo, GIT),
        ("LectureLens · sample course", lecturelens.demo, COURSE),
        ("GitContext · SeatQueue", lambda:gitcontext.build(args.seatqueue), JAVA),
    ]:
        if cases is JAVA and not args.seatqueue:
            continue
        before = perf_counter()
        idx = loader()
        build = round(perf_counter()-before,2)
        rows = evaluate(idx, cases)
        details[name] = rows
        times = sorted(x["ms"] for x in rows)
        groups.append([name,tally(rows,"recall5"),tally(rows,"citation"),tally(rows,"answer"),
                       round(statistics.median(times),1),times[math.ceil(.95*len(times))-1],build])
        print(groups[-1],flush=True)
        for row in rows:
            if not row["answer"]:
                print(row["question"],row["top"],flush=True)
        if idx.lecture:
            negs = details["Out of scope"] = [{"question":q,"declined":idx.ask(q)["refused"]} for q in OUTSIDE]
            print("Declines:",tally(negs,"declined"),[x["question"] for x in negs if not x["declined"]],flush=True)
        if args.generate and cases is not JAVA:
            res = idx.ask(cases[0][0],True)
            details[name+" · draft"] = {k:res[k] for k in ("draft","total_ms")}
            print(res["draft"][:300],res["total_ms"],flush=True)
    report = [
        "# Local evaluation","",
        "These fixed examples check regressions on this computer. They do not estimate accuracy on unseen projects or courses.","",
        "| Collection | Recall@5 | Top citation | Answer check | Median ms | p95 ms | Index s |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
        *["| "+" | ".join(map(str,row))+" |" for row in groups],"",
        f"LectureLens declined **{tally(negs,'declined')}** out-of-scope questions. See results.json for every question and miss.","",
        "GitContext uses the first five distinct ranked paths, even on an abstention. The top citation requires a returned "
        "path and commit. History questions also require a commit message. LectureLens uses PDF page numbers and 15-second "
        "chapter labels for retrieval. A top video citation must land within one second of the scripted start. A refusal "
        "on a covered question counts as a miss for citation and answer checks.","",
        "An answer passes when the default excerpt has the expected citation and all required facts or code fragments "
        "listed in benchmark.py. This is a rule-based check of excerpts. Optional model drafts get a separate smoke test "
        "and are excluded from the scores. Some prompts were used during development.","",
        "Elapsed times are one warm, sequential CPU pass, including hybrid retrieval, reranking and excerpt selection. "
        "The p95 uses nearest rank. Web rendering, network time and optional generation are excluded. Index time includes "
        "model initialization when first needed, and transcription for LectureLens. The synthetic examples have 10 files "
        "and three commits, four PDF pages and a one-minute narrated recording."
    ]
    (ROOT/"RESULTS.md").write_text("\n".join(report)+"\n",encoding="utf8")
    (ROOT/"results.json").write_text(json.dumps(details,indent=2,ensure_ascii=False),encoding="utf8")


if __name__ == "__main__":
    main()
