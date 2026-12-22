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
    def __init__(self) -> None:
        self._items: list[tuple[str, str, dict[str, float], int, int]] = []

    def __len__(self) -> int:
        return len(self._items)

    def add(self, source: str, text: str, start: int = 0, end: int = 0) -> None:
        # start and end are the character location of this chunk in the parsed document.
        if text.strip():
            self._items.append((source, text, embed(text), start, end))

    def search(self, query: str, k: int = 2) -> list[Hit]:
        query_vector = embed(query)
        hits = []
        for source, text, vector, start, end in self._items:
            score = cosine(query_vector, vector)
            if score > 0:
                hits.append(Hit(source, text, score, start, end))
        hits.sort(key=lambda hit: hit.score, reverse=True)
        return hits[:k]
