import json
from pathlib import Path

import pytest

from llm_toolkit.prompts import PromptError, default_repository
from llm_toolkit.loop import run_loop
from llm_toolkit.provider import ScriptedProvider
from llm_toolkit.review import review
from llm_toolkit.schemas import SchemaError, parse_review
from llm_toolkit.tools import developer_tools, execute
from llm_toolkit.types import Completion, Message, ToolCall, Usage


def test_the_prompt_fills_the_request_and_rejects_a_missing_one():
    messages = default_repository().render("code_review", "1.0.0", change_request="Review billing.py")
    assert messages[0].role == "system"
    assert "Review billing.py" in messages[1].content
    with pytest.raises(PromptError):
        default_repository().render("code_review", "1.0.0")


def test_review_json_must_match_the_schema():
    report = parse_review('{"summary":"ok","findings":[],"missing_coverage":[],"unverified_claims":[]}')
    assert report.summary == "ok"
    with pytest.raises(SchemaError):
        parse_review("not json")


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
