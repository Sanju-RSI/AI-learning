# Parse the sample documents, then compare fixed chunks with paragraph chunks.

from pathlib import Path

from chunk import compare_strategies
from ingest import load_documents


def main() -> None:
    root = Path(__file__).resolve().parent / "sample_docs"
    documents = load_documents(root)
    print(f"Parsed {len(documents)} documents from {root.name}")
    for document in documents:
        print()
        print(f"{document.source} [{document.kind}]")
        print(document.text)

    policy = next(document for document in documents if document.source == "leave-policy.md")
    fact = "18 days of annual leave"
    print()
    print(f"Chunk comparison for {policy.source}")
    print(f"Fact checked: {fact}")
    for report in compare_strategies(policy.text, fact, size=20, overlap=5):
        state = "kept in one chunk" if report.fact_in_one_chunk else "split across chunks"
        print(f"- {report.name}: {report.chunks} chunks, average {report.average_chars} chars, fact {state}")


if __name__ == "__main__":
    main()
