import asyncio
import logging
from pathlib import Path
from types import SimpleNamespace

from pydantic import BaseModel, ConfigDict

from llm_toolkit.mcp_server import build_server
from llm_toolkit.observe import compare_prompt_versions, compare_providers, evaluate_review
from llm_toolkit.pdlc import review_product
from llm_toolkit.provider import ClaudeProvider, OllamaProvider, ProviderError
from llm_toolkit.review import ReviewScript, review
from llm_toolkit.tools import Tool, ToolTimeout, execute
from llm_toolkit.types import Completion, Message, Usage


class _Ping(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ready: bool = True


def test_a_timed_out_tool_is_retried_once():
    calls = {"n": 0}

    def handler(args):
        del args
        calls["n"] += 1
        if calls["n"] == 1:
            raise ToolTimeout("timed out once")
        return {"ok": True}

    result = execute([Tool("ping", "ping", _Ping, handler)], Path("."), "ping", {"ready": True})
    assert result["status"] == "ok"
    assert calls["n"] == 2


def test_events_are_structured_logs_and_traces(caplog, sample_repo):
    caplog.set_level(logging.INFO, logger="llm_toolkit")
    result = review(sample_repo, "Review the discount logic in billing.py.")
    assert any('"event": "llm.response"' in record.message for record in caplog.records)
    spans = result["trace"]["opentelemetry"]["resourceSpans"][0]["scopeSpans"][0]["spans"]
    assert any(span["name"] == "tool" for span in spans)
    assert result["trace"]["langfuse"]["trace"]["observations"]
    scores = evaluate_review("Review the discount logic in billing.py.", result["report"], result["tool_results"])
    assert scores["ragas"]["faithfulness"] == 1.0
    assert scores["deepeval"]["success"] is True


def test_prompt_versions_and_providers_can_be_compared(sample_repo):
    compared = compare_prompt_versions(sample_repo, "Review the discount logic in billing.py.")
    styles = {row["version"]: row for row in compared["runs"]}
    assert styles["1.0.0"]["style"] == "zero-shot"
    assert styles["1.0.0"]["has_example"] is False
    assert styles["1.1.0"]["style"] == "few-shot"
    assert styles["1.1.0"]["has_example"] is True
    rows = compare_providers(
        sample_repo,
        "Review the discount logic in billing.py.",
        {"scripted-a": ReviewScript(), "scripted-b": ReviewScript()},
    )
    assert [row["provider"] for row in rows] == ["scripted-a", "scripted-b"]
    assert all(row["status"] == "finished" for row in rows)


def test_the_pdlc_app_reuses_the_toolkit():
    missing = review_product("Let shoppers save a store.")
    assert missing["report"]["ready"] is False
    ready = review_product("Let shoppers save a store. Success metric: 20 percent of users save a store.")
    assert ready["report"]["ready"] is True
    assert ready["report"]["gaps"] == []


def test_mcp_exposes_read_tools_and_not_run_tests(sample_repo):
    server = build_server(sample_repo)
    names = [tool.name for tool in asyncio.run(server.list_tools())]
    assert "run_tests" not in names
    assert {"list_prompts", "validate_review", "search_code", "get_file"} <= set(names)
    prompts = server.calls["list_prompts"]()
    assert {"name": "product_review", "version": "1.0.0"} in prompts
    found = server.calls["search_code"]("percent / 100")
    assert found["status"] == "ok"
    assert found["output"]["matches"]


def test_claude_adapter_maps_a_tool_call_and_a_rate_limit_is_retryable():
    class FakeMessages:
        def create(self, **kwargs):
            self.kwargs = kwargs
            block = SimpleNamespace(type="tool_use", id="toolu_1", name="get_file", input={"path": "billing.py"})
            return SimpleNamespace(content=[block], usage=SimpleNamespace(input_tokens=11, output_tokens=4), model=kwargs["model"], stop_reason="tool_use")

        def stream(self, **kwargs):
            self.kwargs = kwargs
            parent = self

            class Handle:
                text_stream = ["done"]

                def __enter__(self):
                    return self

                def __exit__(self, *args):
                    return False

                def get_final_message(self):
                    parent.kwargs = kwargs
                    return SimpleNamespace(
                        content=[SimpleNamespace(type="text", text="done")],
                        usage=SimpleNamespace(input_tokens=3, output_tokens=1),
                        model=kwargs["model"],
                        stop_reason="end_turn",
                    )

            return Handle()

    fake = FakeMessages()
    client = SimpleNamespace(messages=fake)
    completion = ClaudeProvider(client=client, temperature=0).complete([Message(role="user", content="review")])
    assert completion.tool_calls[0].arguments == {"path": "billing.py"}
    assert fake.kwargs["temperature"] == 0
    streamed = ClaudeProvider(client=client, temperature=0).complete([Message(role="user", content="review")], stream=True)
    assert streamed.content == "done"

    class RateLimited:
        def chat(self, **kwargs):
            raise RuntimeError("429 rate limit")

    try:
        OllamaProvider(model="llama3.2", client=RateLimited()).complete([Message(role="user", content="review")])
    except ProviderError as exc:
        assert exc.retryable is True
    else:
        raise AssertionError("A rate limit should be retryable.")
