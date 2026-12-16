from pathlib import Path

import pytest

from chunk import chunk_fixed, chunk_paragraphs, compare_strategies
from ingest import load_documents, parse_html, parse_markdown

ROOT = Path(__file__).resolve().parent / "sample_docs"
FACT = "18 days of annual leave"


def test_markdown_drops_the_heading_mark_and_keeps_the_fact():
    text = parse_markdown("# Leave policy\n\nEmployees receive **18 days of annual leave**.")
    assert text.startswith("Leave policy\n")
    assert FACT in text
    assert "#" not in text
    assert "**" not in text


def test_html_drops_tags_and_script_text():
    raw = "<p>Train travel needs manager approval.</p><script>var secret = 1;</script>"
    text = parse_html(raw)
    assert text == "Train travel needs manager approval."
    assert "secret" not in text
    assert "<" not in text


def test_loader_reads_documents_and_skips_source_code(tmp_path: Path):
    (tmp_path / "notes.txt").write_text("Desk opens at 9.\n", encoding="utf-8")
    (tmp_path / "app.py").write_text("print(1)\n", encoding="utf-8")
    documents = load_documents(tmp_path)
    assert [document.source for document in documents] == ["notes.txt"]
    assert documents[0].text == "Desk opens at 9."


def test_sample_docs_parse_to_three_kinds():
    documents = load_documents(ROOT)
    assert [(document.source, document.kind) for document in documents] == [
        ("leave-policy.md", "markdown"),
        ("notice.html", "html"),
        ("office-hours.txt", "text"),
    ]
    joined = "\n".join(document.text for document in documents)
    assert FACT in joined
    assert "manager approval" in joined
    assert "9:00 to 18:00" in joined


def test_fixed_chunks_overlap_and_cover_the_text():
    pieces = chunk_fixed("abcdefghij", size=6, overlap=2)
    assert pieces[0] == (0, 6, "abcdef")
    assert pieces[1][0] == 4
    assert pieces[-1][1] == 10
    assert pieces[0][2][-2:] == pieces[1][2][:2]


def test_paragraph_chunks_follow_blank_lines():
    pieces = chunk_paragraphs("one\n\ntwo\nthree")
    assert [piece for _, _, piece in pieces] == ["one", "two\nthree"]


def test_small_fixed_window_splits_the_fact_and_paragraphs_do_not():
    policy = next(document for document in load_documents(ROOT) if document.kind == "markdown")
    reports = {report.name: report for report in compare_strategies(policy.text, FACT, size=20, overlap=5)}
    assert reports["fixed"].fact_in_one_chunk is False
    assert reports["paragraph"].fact_in_one_chunk is True
    assert reports["paragraph"].chunks == 4


def test_bad_fixed_settings_are_rejected():
    with pytest.raises(ValueError):
        chunk_fixed("abc", size=4, overlap=4)
