# Ask the local Ollama model to answer from the retrieved chunks only.

import json
import urllib.request

from cite import citation

HOST = "http://127.0.0.1:11434"
MODEL = "llama3.2"


def answer(question, hits):
    if not hits:
        return "I do not know. The retrieved text does not contain the answer."
    chunks = "\n".join(f"{citation(hit)}: {hit.text}" for hit in hits)
    prompt = (
        "Answer using only these chunks. "
        "If they do not contain the answer, say you do not know.\n\n"
        f"{chunks}\n\nQuestion: {question}"
    )
    body = json.dumps({
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "options": {"temperature": 0},
    }).encode()
    request = urllib.request.Request(HOST + "/api/chat", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=120) as response:
        payload = json.load(response)
    return payload["message"]["content"].strip()
