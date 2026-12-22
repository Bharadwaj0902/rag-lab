"""A separate fixed evaluation, written after tuning the original development prompts."""
import json
from statistics import median
from pathlib import Path
import gitcontext
import lecturelens
from benchmark import evaluate, tally

GIT = [
    ("Where is a user's password sent for authentication?", "accounts.py", ["provider.authenticate"]),
    ("What happens if I try to book a place a second time?", "seats.py", ["guest in roster", "return"]),
    ("How does the service decide whether two time ranges clash?", "schedule.py", ["other_end", "other_start"]),
    ("Which implementation picks the closest venue?", "venues.js", ["distance", "sort"]),
    ("How can I change the port the server binds to?", "README.md", ["DESK_PORT"]),
    ("What triggers an email to a guest?", "email_queue.py", ["confirmation email","reservation"]),
]
COURSE = [
    ("Why should a scaler be fitted after splitting the data?", "p1", ["leaking","test set"]),
    ("What fraction of the flagged photos were actually relevant?", "p2", ["80 percent"]),
    ("Which quantity controls how far the weights move?", "t15", ["learning rate","size"]),
    ("What do we do with dropout at evaluation time?", "p4", ["dropout off"]),
    ("Which direction do derivatives flow through the layers?", "t30", ["output layer","input layer"]),
    ("What signal tells us to stop fitting?", "t45", ["validation loss","improving"]),
]
UNKNOWN = [
    "Which page explains stochastic gradient descent with momentum?",
    "Which optimizer does the professor recommend?",
    "How many training samples should I use for my model?",
    "Does dropout prevent vanishing gradients?",
    "What is the recall score on the test data?",
    "What is the batch size?",
]
if __name__ == "__main__":
    git = gitcontext.demo()
    ll = lecturelens.demo()
    results = {"GitContext":evaluate(git,GIT), "LectureLens":evaluate(ll,COURSE)}
    for name,rows in results.items():
        print(name,"Recall@5",tally(rows,"recall5"),"Citations",tally(rows,"citation"),
              "Answers",tally(rows,"answer"),"Median ms",round(median(x["ms"] for x in rows),1))
        for r in rows:
            if not r["answer"]:
                print(r["question"],r["top"])
    outside = results["Unsupported"] = [{"question":q,"declined":ll.ask(q)["refused"]} for q in UNKNOWN]
    print("Correct declines",tally(outside,"declined"))
    for x in outside:
        if not x["declined"]:
            print(x["question"])
    Path(__file__).with_name("paraphrase-results.json").write_text(json.dumps(results,indent=2),encoding="utf8")
