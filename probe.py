"""Inspect raw retrieval scores on bundled examples. Does not modify any index."""
import gitcontext
import lecturelens
import benchmark
from inference import evidence_margin
import paraphrases


def inspect(index, prompts):
    print(index.name,"| top hit | reranker | cosine | reader margin (course) or score gap (Git)")
    for question, *_ in prompts:
        ranks = index.rank(question)
        score, pid, cross, dense = ranks[0]
        p = index.items[pid]
        print(question[:25],p.page or int(p.start) if index.lecture else p.path,cross,dense,
              evidence_margin(question,p.text) if index.lecture else round(score-ranks[1][0],1))


if __name__ == "__main__":
    inspect(gitcontext.demo(),paraphrases.GIT + [("How do I launch a rocket?",)])
    inspect(lecturelens.demo(),paraphrases.COURSE + [(q,) for q in paraphrases.UNKNOWN]
            + benchmark.COURSE + [(q,) for q in benchmark.OUTSIDE])
