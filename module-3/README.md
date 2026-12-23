# Module 3

RAG layer for documents and a small code repo. Embeddings come from Ollama `nomic-embed-text`. Answers come from Ollama `llama3.2`. Both use `http://127.0.0.1:11434`.

Ollama must already be running with those two models before the commands below.

## Layout

| Folder | What is in it |
| --- | --- |
| `src/` | Ingest, chunking, embeddings, memory store, hybrid search, citations, answers |
| `scripts/` | Commands you run |
| `tests/` | Tests |
| `sample_docs/` | Leave policy, office hours, travel notice |
| `sample_code/` | Small Python repo used by the code Q&A |

## Run

Run these from the module-3 folder.

1. Parse the sample documents and compare the two chunking strategies.

```bash
python3 scripts/run_ingest.py
```

You should see 3 documents, then a fixed-window result that splits "18 days of annual leave", and a paragraph result that keeps that fact in one chunk.

2. Store the document chunks and print the closest chunk for two questions.

```bash
python3 scripts/run_store.py
```

3. Ask one document question. The model answers from the retrieved chunk, then the script prints the citation.

```bash
python3 scripts/ask.py
```

A citation looks like `leave-policy.md chars 14-56`. That span is the sentence in the parsed file.

4. Ask one code question. This prints the vector hit, the grep hits, and the model answer.

```bash
python3 scripts/ask_code.py
```

The vector hit and the first grep hit should both be `billing.py`. The answer for a 10 percent discount on 200 is 180.

5. Run the fixed question benchmark. It prints a score for vector, hybrid, and rerank.

```bash
python3 scripts/run_benchmark.py
```

6. Show one MCP search result. This needs the Module 2 virtualenv because the `mcp` package is installed there.

```bash
../module-2-llm-toolkit/venv/bin/python scripts/mcp_server.py
```

Add `--serve` only when an MCP client should connect and the process should stay open.

## Test

From the module-3 folder:

```bash
../module-2-llm-toolkit/venv/bin/python -m pytest -q
```

`pytest` is in that virtualenv, not in system Python. The config in `pytest.ini` already points at `src/` and `tests/`.

Pass looks like `23 passed`.

The code tests cover three cases:

- A question about kubernetes matches nothing, so the answer is "I do not know."
- A tea question is answered from `kitchen.py`, not `billing.py`.
- "staff discount" returns both `old_policy.py` (10 percent) and `new_policy.py` (20 percent).
