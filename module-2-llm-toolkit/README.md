# Module 2

A code review that searches a folder, reads a file, and returns JSON.

The sample is `sample_repo/billing.py`. A 10 percent discount on 200 should return 180. The function divides the percent by 100 twice. The test only checks a zero discount.

## Run it

```bash
./venv/bin/pytest
python3 review.py
```

No API key. The model is scripted, and it still walks the real tool loop: search, read the file, return JSON.

## What is included

| Piece | File | What it does |
| --- | --- | --- |
| Messages and token counts | `src/llm_toolkit/types.py` | `system`, `user`, `assistant`, `tool` |
| One prompt, version `1.0.0` | `src/llm_toolkit/prompts.py` | The review rules and the change request |
| Scripted model | `src/llm_toolkit/provider.py` | A queue of replies so the demo runs offline |
| Review JSON | `src/llm_toolkit/schemas.py` | Pydantic rejects text that is not the expected object |
| `search_code` and `get_file` | `src/llm_toolkit/tools.py` | Extra arguments are rejected. A path outside the folder is rejected |
| Loop | `src/llm_toolkit/loop.py` | Append the model reply and the tool result, then call the model again |
| Review | `src/llm_toolkit/review.py` | Ties the prompt, the loop, and the JSON check together |

The message list is the state. Each model call and each tool result is appended to it. The loop stops when the model returns text, or after `max_iterations`. A verified finding is kept only when the quoted line was in the file `get_file` returned.

The printed JSON shows the two tool calls, the finding, the missing test, and the latency and token counts for each model call.

## Not in this folder yet

- A second prompt version, with an example in the text
- Retries and timeouts
- A real model adapter, such as Ollama or Claude
- A context-size stop
- `run_tests`, with a person confirming before it runs
- An HTTP page, MCP, and evaluation tools such as Ragas or Langfuse
