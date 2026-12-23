# Ask local Ollama for an embedding vector.

import json
import math
import urllib.request

HOST = "http://127.0.0.1:11434"
MODEL = "nomic-embed-text"
_cache = {}


def embed(text):
    text = text.strip()
    if not text:
        return []
    if text in _cache:
        return _cache[text]

    body = json.dumps({"model": MODEL, "input": text}).encode()
    request = urllib.request.Request(
        HOST + "/api/embed",
        data=body,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        vector = json.load(response)["embeddings"][0]

    _cache[text] = vector
    return vector


def cosine(left, right):
    if not left or not right:
        return 0.0
    dot = sum(a * b for a, b in zip(left, right))
    left_size = math.sqrt(sum(a * a for a in left))
    right_size = math.sqrt(sum(b * b for b in right))
    if left_size == 0 or right_size == 0:
        return 0.0
    return dot / (left_size * right_size)
