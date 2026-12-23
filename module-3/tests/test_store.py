import math
from pathlib import Path

from chunk import chunk_paragraphs
from embed import cosine, embed
from ingest import load_documents
from store import MemoryStore

ROOT = Path(__file__).resolve().parents[1] / "sample_docs"


def test_same_text_has_score_one():
    vector = embed("annual leave days")
    assert math.isclose(cosine(vector, vector), 1)


def test_leave_text_is_closer_than_travel_text():
    query = embed("annual leave days")
    leave = cosine(query, embed("Employees receive 18 days of annual leave."))
    travel = cosine(query, embed("Train travel needs manager approval."))
    assert leave > travel


def test_search_finds_the_leave_sentence():
    store = MemoryStore()
    for document in load_documents(ROOT):
        for _, _, paragraph in chunk_paragraphs(document.text):
            store.add(document.source, paragraph)
    hits = store.search("How many days of annual leave?", k=1)
    assert hits[0].source == "leave-policy.md"
    assert "18 days of annual leave" in hits[0].text


def test_related_question_scores_higher_than_an_unrelated_one():
    store = MemoryStore()
    store.add("notes.txt", "Visitors sign in at reception.")
    related = store.search("Where do visitors sign in?", k=1)[0].score
    unrelated = store.search("kubernetes replica count", k=1)[0].score
    assert related > unrelated
