# Store paragraph chunks, then print the closest chunk for each question.

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from chunk import chunk_paragraphs
from cite import citation
from ingest import load_documents
from store import MemoryStore


def main():
    root = Path(__file__).resolve().parents[1] / "sample_docs"
    store = MemoryStore()
    for document in load_documents(root):
        for start, end, paragraph in chunk_paragraphs(document.text):
            store.add(document.source, paragraph, start, end)

    print(f"Stored {len(store)} chunks")
    questions = (
        "How many days of annual leave?",
        "Where do visitors sign in?",
    )
    for question in questions:
        print()
        print(question)
        hits = store.search(question, k=1)
        if not hits:
            print("No close chunk")
            continue
        hit = hits[0]
        print(f"{citation(hit)} ({hit.score:.2f}): {hit.text}")


if __name__ == "__main__":
    main()
