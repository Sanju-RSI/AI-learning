from answer import answer
from codebase import ROOT, code_store, grep_code
from hybrid import retrieve


def test_vector_and_grep_find_the_billing_file():
    question = "10 percent discount on 200"
    hits = retrieve(code_store(), question, "rerank")
    grep_hits = grep_code(ROOT, question)
    assert hits[0].source == "billing.py"
    assert grep_hits[0][0] == "billing.py"


def test_missing_question_returns_nothing():
    question = "kubernetes replica count"
    assert grep_code(ROOT, question) == []
    assert retrieve(code_store(), question, "rerank") == []
    assert answer(question, []) == "I do not know. The retrieved text does not contain the answer."


def test_irrelevant_file_is_not_the_top_hit():
    hits = retrieve(code_store(), "boil water before adding tea", "rerank")
    assert hits[0].source == "kitchen.py"


def test_conflicting_discount_files_both_come_back():
    hits = retrieve(code_store(), "staff discount", "rerank", k=2)
    sources = {hit.source for hit in hits}
    assert sources == {"old_policy.py", "new_policy.py"}
    texts = " ".join(hit.text for hit in hits)
    assert "10 percent" in texts
    assert "20 percent" in texts
