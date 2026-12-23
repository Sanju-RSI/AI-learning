# Ask one question and print the chunk with its file location.

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from answer import answer
from benchmark import load_store
from cite import citation
from hybrid import retrieve


def main():
    question = "How many days of annual leave?"
    hits = retrieve(load_store(), question, "rerank")
    print(question)
    print(answer(question, hits))
    for hit in hits:
        print(citation(hit))


if __name__ == "__main__":
    main()
