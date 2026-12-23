import asyncio
from pathlib import Path

from answer import answer
from benchmark import load_store
from cite import citation
from hybrid import retrieve
from ingest import load_documents
from mcp_server import build_server

ROOT = Path(__file__).resolve().parents[1] / "sample_docs"


def test_missing_chunks_do_not_call_the_model():
    assert answer("What is the refund window?", []) == "I do not know. The retrieved text does not contain the answer."


def test_citation_lands_on_the_same_characters_in_the_file():
    store = load_store()
    hit = retrieve(store, "How many days of annual leave?", "rerank")[0]
    policy = next(document for document in load_documents(ROOT) if document.source == "leave-policy.md")
    assert hit.source == "leave-policy.md"
    assert policy.text[hit.start:hit.end] == hit.text
    assert "18 days of annual leave" in hit.text
    assert citation(hit) == f"leave-policy.md chars {hit.start}-{hit.end}"


def test_mcp_exposes_search_and_returns_the_citation():
    server = build_server(load_store())
    names = [tool.name for tool in asyncio.run(server.list_tools())]
    assert names == ["search_docs"]
    found = server.calls["search_docs"]("How many days of annual leave?", 1)
    assert found[0]["citation"].startswith("leave-policy.md chars ")
    assert "18 days of annual leave" in found[0]["text"]
    assert server.calls["search_docs"]("What is the refund window?") == []
