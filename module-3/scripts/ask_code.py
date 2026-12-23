# Code Q&A on sample_code. Same retrieve and answer calls as the docs app.

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from answer import answer
from cite import citation
from codebase import ROOT, code_store, grep_code
from hybrid import retrieve


def main():
    question = "What does a 10 percent discount on 200 return?"
    hits = retrieve(code_store(), question, "rerank")
    print(question)
    print("vector:")
    for hit in hits:
        print(f"{citation(hit)}: {hit.text}")
    print("grep:")
    for name, line_no, line in grep_code(ROOT, question):
        print(f"{name}:{line_no}: {line}")
    print(answer(question, hits))


if __name__ == "__main__":
    main()
