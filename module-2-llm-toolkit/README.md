# Module 2

Module 2 has two parts. First, a reusable toolkit for calling a model, storing prompts, checking JSON, and running tools. Second, an SDLC assistant that uses that toolkit to review a code change.

`sample_repo/billing.py` is the small file the assistant reviews. A 10 percent discount on 200 should return 180. The function divides the percent by 100 twice. The test only checks a zero discount.

## Run what is already here

```bash
./venv/bin/pytest
python3 review.py
python3 serve.py
```

No API key. `python3 review.py` searches `billing.py`, reads it, and prints a JSON review. A finding stays verified only when the quoted line came from `get_file`.

## Flow

Build the toolkit first. The assistant should call those pieces instead of growing its own model and tool code.

| Step | What to build | Status | Where it lives |
| --- | --- | --- | --- |
| 1 | Messages: system, user, assistant, tool. Record input tokens, output tokens, and latency. | Done | `src/llm_toolkit/types.py`, `src/llm_toolkit/loop.py` |
| 2 | A prompt repository with a name and a version. | Done for two versions. `1.0.0` has the rules. `1.1.0` adds one example. | `src/llm_toolkit/prompts.py` |
| 3 | Validate the model's JSON with Pydantic. | Done | `src/llm_toolkit/schemas.py` |
| 4 | Tools with an input schema: `search_code`, `get_file`, `run_tests`. | Done. | `src/llm_toolkit/tools.py` |
| 5 | Run a tool only after the arguments are valid and the path stays inside the folder. Then add timeout, retry, and a clear error. | Done. Bad arguments and paths outside the folder are rejected. `run_tests` runs only when `confirm` is true, stops on a timeout, and retries that timeout once. | `src/llm_toolkit/tools.py` |
| 6 | Loop: call the model, run the tool, append the result, call the model again. Stop on a final answer, on an iteration limit, and on a context limit. | Done | `src/llm_toolkit/loop.py` |
| 7 | A provider adapter so the loop does not care which model it calls. Handle streaming, timeout, retry, and rate limit. | Done. Scripted, Ollama, and Claude use the same loop. A timeout or rate limit is retried. A bad request is not. Claude can stream. Temperature defaults to 0. | `src/llm_toolkit/provider.py` |
| 8 | The review assistant: prompt, loop, and the rule that a quote must appear in the file that was read. | Done for this sample | `src/llm_toolkit/review.py` |
| 9 | Tests for a bad tool call, a failed model call, a context limit, and a finding that invents a quote. Keep latency and tokens visible. | Done for those cases. | `tests/test_review.py` |
| 10 | An HTTP API and a simple page that keep the session. | Done. `POST /reviews` stores the result. `GET /reviews/{session_id}` reads it back. The page at `/` does both. | `src/llm_toolkit/api.py` |
| 11 | Expose the prompt list, JSON check, and the read-only tools through MCP. Leave `run_tests` off MCP. | Done. | `src/llm_toolkit/mcp_server.py` |
| 12 | Compare prompts and providers. Record groundedness scores and export a trace. | Done. Zero-shot `1.0.0` is compared with few-shot `1.1.0`. The same review can run through two providers. Scores use the faithfulness, relevancy, precision, and recall names. Traces export in OpenTelemetry and Langfuse shape. These scores are computed from the tool results in this repo. They are not a hosted Ragas or Langfuse project. | `src/llm_toolkit/observe.py` |

## Reuse

The SDLC review and the PDLC product-note review both use the same prompt repository, Pydantic check, provider adapter, and loop. `review_product` in `src/llm_toolkit/pdlc.py` is the second app. MCP exposes `list_prompts`, `validate_review`, `search_code`, and `get_file` only.

`python3 serve.py` serves the page at `http://127.0.0.1:8765`. It reviews `sample_repo` and keeps each result under a session id.

Claude uses the same loop when `anthropic` is installed and `ANTHROPIC_API_KEY` is set. The tests use a fake Claude client, so they do not call the live API.

To call Ollama instead of the scripted model:

```bash
LLM_PROVIDER=ollama OLLAMA_MODEL=llama3.2 python3 review.py
```

## What a run does today

`python3 review.py` does this:

1. Render prompt `code_review` `1.1.0` with the change request. `PROMPT_VERSION=1.0.0` uses the version without the example.
2. The scripted model calls `search_code` for `percent / 100`.
3. The executor checks the arguments and keeps the path inside `sample_repo`.
4. The scripted model calls `get_file` on the match.
5. The scripted model returns review JSON.
6. Pydantic checks the JSON. A verified quote must be text that `get_file` returned.
7. The printout includes the tool results, the finding, the missing test, and the token and latency events.
