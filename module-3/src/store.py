# Keep chunk vectors in memory and return the closest ones.

from dataclasses import dataclass

from embed import cosine, embed


@dataclass(frozen=True)
class Hit:
    source: str
    text: str
    score: float
    start: int = 0
    end: int = 0


class MemoryStore:
    def __init__(self):
        self._items = []  # source, text, vector, start, end

    def __len__(self):
        return len(self._items)

    def add(self, source, text, start=0, end=0):
        if text.strip():
            self._items.append((source, text, embed("search_document: " + text), start, end))

    def search(self, query, k=2):
        query_vector = embed("search_query: " + query)
        hits = []
        for source, text, vector, start, end in self._items:
            score = cosine(query_vector, vector)
            if score > 0:
                hits.append(Hit(source, text, score, start, end))
        hits.sort(key=lambda hit: hit.score, reverse=True)
        return hits[:k]
