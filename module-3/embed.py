# Turn text into a vector of word weights.

import math
import re


def embed(text: str) -> dict[str, float]:
    # Shared words make two vectors closer. A model embedding can replace this later.
    counts: dict[str, float] = {}
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        if len(word) < 3:
            continue
        counts[word] = counts.get(word, 0) + 1
    total = math.sqrt(sum(count * count for count in counts.values()))
    if total == 0:
        return {}
    return {word: count / total for word, count in counts.items()}


def cosine(left: dict[str, float], right: dict[str, float]) -> float:
    return sum(weight * right[word] for word, weight in left.items() if word in right)
