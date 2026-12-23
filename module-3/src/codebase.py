# Load a small code repo into the same store the docs app uses.

from pathlib import Path

from chunk import chunk_paragraphs
from hybrid import content_words
from store import MemoryStore

ROOT = Path(__file__).resolve().parents[1] / "sample_code"


def load_code(root):
    files = []
    for path in sorted(root.rglob("*.py")):
        if path.is_file():
            files.append((str(path.relative_to(root)), path.read_text(encoding="utf-8")))
    return files


def code_store(root=ROOT):
    store = MemoryStore()
    for name, text in load_code(root):
        for start, end, piece in chunk_paragraphs(text):
            store.add(name, piece, start, end)
    return store


def grep_code(root, query):
    # Same content words as hybrid search, then rank lines by how many match.
    words = content_words(query)
    found = []
    for name, text in load_code(root):
        for line_no, line in enumerate(text.splitlines(), start=1):
            line_words = set(content_words(line))
            score = sum(word in line_words for word in words)
            if score:
                found.append((score, name, line_no, line.strip()))
    found.sort(reverse=True)
    return [(name, line_no, line) for score, name, line_no, line in found]
