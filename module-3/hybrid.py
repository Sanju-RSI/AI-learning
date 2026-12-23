# Mix vector score with keyword overlap, then optionally rerank by word order.

import re

from store import Hit

STOP = {"the", "and", "for", "how", "what", "does", "this", "that", "with", "from", "are", "who", "when", "where"}


def content_words(text):
    # Stop words sit in almost every chunk, so they are not a real match.
    return [
        word
        for word in re.findall(r"[a-z0-9]+", text.lower())
        if len(word) >= 3 and word not in STOP
    ]


def keyword_score(query, text):
    wanted = content_words(query)
    if not wanted:
        return 0.0
    found = set(content_words(text))
    return sum(1 for word in wanted if word in found) / len(wanted)


def in_order(query, text):
    # True when the query words show up in the chunk in the same order.
    cursor = 0
    found = content_words(text)
    for word in content_words(query):
        while cursor < len(found) and found[cursor] != word:
            cursor += 1
        if cursor == len(found):
            return False
        cursor += 1
    return True


def hybrid_search(store, query, k=2, rerank=False):
    mixed = []
    for hit in store.search(query, k=len(store)):
        overlap = keyword_score(query, hit.text)
        if overlap == 0:
            continue
        mixed.append(Hit(hit.source, hit.text, (hit.score + overlap) / 2, hit.start, hit.end))
    if rerank:
        mixed.sort(key=lambda hit: (in_order(query, hit.text), hit.score), reverse=True)
    else:
        mixed.sort(key=lambda hit: hit.score, reverse=True)
    return mixed[:k]


def retrieve(store, query, mode, k=1):
    if mode == "vector":
        return store.search(query, k=k)
    return hybrid_search(store, query, k=k, rerank=mode == "rerank")
