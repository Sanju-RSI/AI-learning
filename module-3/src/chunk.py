# Split plain text into chunks and compare the two strategies.

from dataclasses import dataclass


@dataclass(frozen=True)
class StrategyReport:
    name: str
    chunks: int
    average_chars: int
    fact_in_one_chunk: bool


def chunk_fixed(text, size=200, overlap=40):
    # Each next chunk starts `overlap` characters before the previous one ends.
    if size <= 0 or overlap < 0 or overlap >= size:
        raise ValueError("overlap must be smaller than size")
    if not text:
        return []

    pieces = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        pieces.append((start, end, text[start:end]))
        if end == len(text):
            break
        start = end - overlap
    return pieces


def chunk_paragraphs(text):
    # A blank line starts a new chunk, so a sentence is not cut in half.
    pieces = []
    cursor = 0
    for block in text.split("\n\n"):
        paragraph = block.strip()
        if not paragraph:
            continue
        start = text.find(paragraph, cursor)
        end = start + len(paragraph)
        pieces.append((start, end, paragraph))
        cursor = end
    return pieces


def compare_strategies(text, fact, size=200, overlap=40):
    # fact_in_one_chunk is true only when the whole fact sits inside one chunk.
    strategies = {
        "fixed": chunk_fixed(text, size, overlap),
        "paragraph": chunk_paragraphs(text),
    }
    reports = []
    for name, pieces in strategies.items():
        lengths = [len(piece) for _, _, piece in pieces]
        average = round(sum(lengths) / len(lengths)) if lengths else 0
        whole = any(fact in piece for _, _, piece in pieces)
        reports.append(StrategyReport(name, len(pieces), average, whole))
    return reports
