# Grade the same fixed questions against one retrieval mode.

from dataclasses import dataclass
from pathlib import Path

from chunk import chunk_paragraphs
from ingest import load_documents
from store import Hit, MemoryStore


@dataclass(frozen=True)
class Case:
    question: str
    expect: str


# expect is text the top chunk must contain. An empty expect means no chunk should come back.
CASES = (
    Case("How many days of annual leave?", "18 days of annual leave"),
    Case("Where do visitors sign in?", "sign in at reception"),
    Case("Who approves train travel?", "manager approval"),
    Case("How many sick leave days?", "Sick leave is 10 days"),
    Case("When is the office closed?", "public holidays"),
    Case("What is the refund window?", ""),
    # The annual-leave sentence says "days" before "leave". This question wants the other order.
    Case("leave days", "Sick leave is 10 days"),
)


def load_store() -> MemoryStore:
    root = Path(__file__).resolve().parent / "sample_docs"
    store = MemoryStore()
    for document in load_documents(root):
        for start, end, paragraph in chunk_paragraphs(document.text):
            store.add(document.source, paragraph, start, end)
    return store


def grade(hits: list[Hit], case: Case) -> bool:
    if not case.expect:
        return not hits
    return bool(hits) and case.expect in hits[0].text
