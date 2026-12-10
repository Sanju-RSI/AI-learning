import json
from pathlib import Path

import pytest

from llm_toolkit.prompts import PromptError, default_repository
from llm_toolkit.loop import run_loop
from llm_toolkit.provider import OllamaProvider, ProviderError, ScriptedProvider, complete_with_retry
from llm_toolkit.review import review
from llm_toolkit.schemas import SchemaError, parse_review
from llm_toolkit.tools import developer_tools, execute
from llm_toolkit.types import Completion, Message, ToolCall, Usage


def test_the_prompt_fills_the_request_and_rejects_a_missing_one():
    messages = default_repository().render("code_review", "1.0.0", change_request="Review billing.py")
    example = default_repository().render("code_review", "1.1.0", change_request="Review billing.py")
    assert messages[0].role == "system"
    assert "Review billing.py" in messages[1].content
    assert "Example:" not in messages[1].content
    assert "Example:" in example[1].content
    with pytest.raises(PromptError):
        default_repository().render("code_review", "1.0.0")


def test_review_json_must_match_the_schema():
    report = parse_review('{"summary":"ok","findings":[],"missing_coverage":[],"unverified_claims":[]}')
    assert report.summary == "ok"
    with pytest.raises(SchemaError):
        parse_review("not json")


def test_run_tests_waits_for_confirm_and_reports_the_sample(sample_repo: Path):
    tools = developer_tools(sample_repo)
    blocked = execute(tools, sample_repo, "run_tests", {"confirm": False})
    assert blocked["status"] == "rejected"
    assert "confirm" in blocked["error"]
    ran = execute(tools, sample_repo, "run_tests", {"confirm": True, "path": "tests/test_billing.py"})
    assert ran["status"] == "ok"
    assert ran["output"]["passed"] is True


def test_run_tests_stops_when_the_timeout_is_hit(tmp_path: Path):
    (tmp_path / "test_slow.py").write_text("import time\n\ndef test_slow():\n    time.sleep(5)\n", encoding="utf-8")
    result = execute(developer_tools(tmp_path), tmp_path, "run_tests", {"confirm": True, "timeout_seconds": 1})
    assert result["status"] == "error"
    assert "timed out" in result["error"]


def test_bad_arguments_and_paths_outside_the_folder_are_rejected(tmp_path: Path):
    (tmp_path / "billing.py").write_text("return price * (1 - (percent / 100) / 100)\n", encoding="utf-8")
    tools = developer_tools(tmp_path)
    extra = execute(tools, tmp_path, "get_file", {"path": "billing.py", "sudo": True})
    assert extra["status"] == "rejected"
    outside = execute(tools, tmp_path, "get_file", {"path": "../secrets.txt"})
    assert outside["status"] == "rejected"
    assert "outside" in outside["error"]


def test_the_loop_stops_when_the_iteration_budget_is_spent(tmp_path: Path):
    provider = ScriptedProvider(
        [
            Completion(
                tool_calls=[ToolCall(id="1", name="search_code", arguments={"query": "price"})],
                usage=Usage(input_tokens=2, output_tokens=1),
                model="scripted",
                finish_reason="tool_calls",
            )
        ]
    )
    result = run_loop(
        provider,
        developer_tools(tmp_path),
        [Message(role="user", content="start")],
        workspace=tmp_path,
        max_iterations=1,
    )
    assert result["status"] == "max_iterations"
    assert provider.calls == 1
    assert result["tool_results"][0]["status"] == "ok"


def test_the_sample_review_reads_billing_and_quotes_the_bug(sample_repo: Path):
    result = review(sample_repo, "Review the discount logic in billing.py.")
    assert result["status"] == "finished"
    assert [item["name"] for item in result["tool_results"]] == ["search_code", "get_file"]
    finding = result["report"]["findings"][0]
    assert finding["verified"] is True
    assert finding["evidence"][0]["path"] == "billing.py"
    assert result["report"]["missing_coverage"]


def test_a_quote_the_tool_did_not_return_is_not_verified(tmp_path: Path):
    (tmp_path / "billing.py").write_text("return price * (1 - (percent / 100) / 100)\n", encoding="utf-8")
    report = {
        "summary": "Guess.",
        "findings": [
            {
                "severity": "low",
                "summary": "This file handles taxes.",
                "evidence": [{"path": "billing.py", "note": "tax rate is 18 percent"}],
                "verified": True,
            }
        ],
        "missing_coverage": [],
        "unverified_claims": [],
    }
    provider = ScriptedProvider(
        [
            Completion(
                tool_calls=[ToolCall(id="1", name="get_file", arguments={"path": "billing.py"})],
                usage=Usage(input_tokens=2, output_tokens=1),
                model="scripted",
                finish_reason="tool_calls",
            ),
            Completion(content=json.dumps(report), usage=Usage(input_tokens=4, output_tokens=4), model="scripted"),
        ]
    )
    result = review(tmp_path, "Review billing.py", provider=provider)
    assert result["report"]["findings"][0]["verified"] is False
    assert result["report"]["unverified_claims"]


def test_a_timeout_is_retried_and_a_bad_request_is_not():
    recovered = ScriptedProvider(
        [
            ProviderError("timed out", retryable=True),
            Completion(content="done", model="scripted", usage=Usage(input_tokens=3, output_tokens=1)),
        ]
    )
    result = complete_with_retry(recovered, [Message(role="user", content="hello")])
    assert result.content == "done"
    assert recovered.calls == 2

    rejected = ScriptedProvider([ProviderError("bad request", retryable=False)])
    with pytest.raises(ProviderError, match="bad request"):
        complete_with_retry(rejected, [Message(role="user", content="hello")], attempts=3)
    assert rejected.calls == 1


def test_the_loop_stops_before_calling_the_model_when_the_prompt_is_too_long(tmp_path: Path):
    provider = ScriptedProvider(
        [Completion(content="should not run", model="scripted", usage=Usage(input_tokens=1, output_tokens=1))]
    )
    result = run_loop(
        provider,
        developer_tools(tmp_path),
        [Message(role="user", content="this prompt is already larger than one token")],
        workspace=tmp_path,
        max_context_tokens=1,
    )
    assert result["status"] == "context_limit"
    assert provider.calls == 0


def test_ollama_adapter_maps_a_tool_call():
    from types import SimpleNamespace

    class FakeOllama:
        def chat(self, **kwargs):
            self.kwargs = kwargs
            call = SimpleNamespace(function=SimpleNamespace(name="get_file", arguments={"path": "billing.py"}))
            return SimpleNamespace(
                message=SimpleNamespace(content="", tool_calls=[call]),
                prompt_eval_count=8,
                eval_count=2,
                model=kwargs["model"],
            )

    fake = FakeOllama()
    completion = OllamaProvider(model="llama3.2", client=fake).complete([Message(role="user", content="review")])
    assert completion.tool_calls[0].arguments == {"path": "billing.py"}
    assert completion.usage.input_tokens == 8
    assert fake.kwargs["model"] == "llama3.2"
