from benchmark import CASES, grade, load_store
from hybrid import in_order, retrieve


def test_vector_misses_the_stopword_question_and_the_word_order_question():
    store = load_store()
    marks = {case.question: grade(retrieve(store, case.question, "vector"), case) for case in CASES}
    assert marks["How many days of annual leave?"] is True
    assert marks["What is the refund window?"] is False
    assert marks["leave days"] is False
    assert sum(marks.values()) == 5


def test_hybrid_rejects_a_question_that_only_shares_stop_words():
    store = load_store()
    refund = next(case for case in CASES if case.question == "What is the refund window?")
    ordered = next(case for case in CASES if case.question == "leave days")
    assert grade(retrieve(store, refund.question, "hybrid"), refund) is True
    assert grade(retrieve(store, ordered.question, "hybrid"), ordered) is False


def test_words_in_order_prefers_the_sick_leave_sentence():
    assert in_order("leave days", "Sick leave is 10 days.") is True
    assert in_order("leave days", "Employees receive 18 days of annual leave.") is False


def test_rerank_passes_every_fixed_question():
    store = load_store()
    assert all(grade(retrieve(store, case.question, "rerank"), case) for case in CASES)
