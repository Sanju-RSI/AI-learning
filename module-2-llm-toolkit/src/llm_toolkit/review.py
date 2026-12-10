import json
import os
from pathlib import Path

from llm_toolkit.loop import run_loop
from llm_toolkit.prompts import default_repository
from llm_toolkit.provider import OllamaProvider, ScriptedProvider
from llm_toolkit.schemas import ReviewReport, SchemaError, parse_review
from llm_toolkit.tools import developer_tools
from llm_toolkit.types import Completion, Message, ToolCall, Usage

_NOTE = "return price * (1 - (percent / 100) / 100)"


class ReviewScript(ScriptedProvider):
    def __init__(self):
        super().__init__([])
        self.model = "scripted-review"

    def complete(self, messages: list[Message], *, tools: list | None = None) -> Completion:
        del tools
        self.calls += 1
        usage = Usage(input_tokens=max(1, sum(len(message.content) for message in messages) // 4), output_tokens=24)
        names = {message.name for message in messages if message.role == "tool"}
        if "search_code" not in names:
            call = ToolCall(id=f"search-{self.calls}", name="search_code", arguments={"query": "percent / 100"})
        elif "get_file" not in names:
            call = ToolCall(id=f"file-{self.calls}", name="get_file", arguments={"path": _first_path(messages) or "billing.py"})
        else:
            path, content = _file_result(messages)
            return Completion(content=json.dumps(_report(path, content)), usage=usage, model=self.model, finish_reason="stop")
        return Completion(tool_calls=[call], usage=usage, model=self.model, finish_reason="tool_calls")


def review(
    workspace: Path,
    change_request: str,
    provider=None,
    *,
    prompt_version: str = "1.1.0",
    max_iterations: int = 4,
    max_context_tokens: int = 8000,
) -> dict:
    if provider is None:
        provider = ReviewScript()
    messages = default_repository().render("code_review", prompt_version, change_request=change_request)
    outcome = run_loop(
        provider,
        developer_tools(workspace),
        messages,
        workspace=workspace,
        max_iterations=max_iterations,
        max_context_tokens=max_context_tokens,
    )
    report = None
    schema_error = None
    if outcome["status"] == "finished" and outcome["text"]:
        try:
            report = _check_claims(parse_review(outcome["text"]), outcome["tool_results"])
        except SchemaError as exc:
            schema_error = str(exc)
    return {
        "status": outcome["status"],
        "iterations": outcome["iterations"],
        "report": report.model_dump() if report else None,
        "schema_error": schema_error,
        "tool_results": outcome["tool_results"],
        "events": outcome["events"],
        "trace": outcome["trace"],
    }


def _check_claims(report: ReviewReport, tool_results: list[dict]) -> ReviewReport:
    snippets: dict[str, str] = {}
    for result in tool_results:
        if result["status"] == "ok" and result["name"] == "get_file" and result["output"]:
            snippets[result["output"]["path"]] = result["output"].get("content") or ""
    unverified = list(report.unverified_claims)
    findings = []
    for finding in report.findings:
        verified = finding.verified
        for evidence in finding.evidence:
            content = snippets.get(evidence.path)
            if content is None or evidence.note not in content:
                verified = False
                unverified.append(f"'{finding.summary}' is not backed by get_file for {evidence.path}.")
        findings.append(finding.model_copy(update={"verified": verified}))
    return report.model_copy(update={"findings": findings, "unverified_claims": unverified})


def _first_path(messages: list[Message]) -> str | None:
    for message in messages:
        if message.name != "search_code":
            continue
        output = _message_output(message)
        matches = output.get("matches") or []
        if matches:
            return matches[0]["path"]
    return None


def _file_result(messages: list[Message]) -> tuple[str, str]:
    path = "billing.py"
    content = ""
    for message in messages:
        if message.name != "get_file":
            continue
        output = _message_output(message)
        path = output.get("path") or path
        content = output.get("content") or content
    return path, content


def _message_output(message: Message) -> dict:
    body = json.loads(message.content)
    return body.get("output") or {}


def _report(path: str, content: str) -> dict:
    if _NOTE not in content:
        return {
            "summary": "The discount line was not in the file that was read.",
            "findings": [],
            "missing_coverage": [],
            "unverified_claims": ["No quote was available from get_file."],
        }
    return {
        "summary": "apply_discount divides the percent by 100 twice, so a 10 percent discount is far too small.",
        "findings": [
            {
                "severity": "high",
                "summary": "The percent is divided by 100 twice before it is subtracted from 1.",
                "evidence": [{"path": path, "note": _NOTE}],
                "verified": True,
            }
        ],
        "missing_coverage": ["No test calls apply_discount with a percent such as 10."],
        "unverified_claims": [],
    }


def build_provider():
    choice = os.environ.get("LLM_PROVIDER", "scripted").lower()
    if choice != "ollama":
        return ReviewScript()
    model = os.environ.get("OLLAMA_MODEL", "llama3.2")
    host = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")
    return OllamaProvider(model=model, host=host)


def main() -> None:
    import sys

    if len(sys.argv) > 2:
        workspace = Path(sys.argv[2])
    else:
        workspace = Path(__file__).resolve().parents[2] / "sample_repo"
    if len(sys.argv) > 1:
        request = sys.argv[1]
    else:
        request = "Review the discount logic in billing.py."
    prompt_version = os.environ.get("PROMPT_VERSION", "1.1.0")
    result = review(workspace, request, provider=build_provider(), prompt_version=prompt_version)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
