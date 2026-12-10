import json
import logging
from pathlib import Path

logger = logging.getLogger("llm_toolkit")

LIMITATIONS = (
    "The model can invent a quote, so a finding stays verified only when that line came back from get_file. "
    "The loop stops when the prompt passes the context limit. Temperature defaults to 0. "
    "A path outside the folder is rejected, and run_tests does not run unless confirm is true."
)


def log_event(event: str, **fields) -> None:
    logger.info(json.dumps({"event": event, **fields}, default=str))


class Tracer:
    def __init__(self) -> None:
        self.spans: list[dict] = []

    def span(self, name: str, **attributes) -> None:
        self.spans.append({"name": name, "attributes": attributes})

    def export(self) -> dict:
        return {
            "opentelemetry": {"resourceSpans": [{"scopeSpans": [{"spans": self.spans}]}]},
            "langfuse": {"trace": {"name": "review", "observations": self.spans}},
        }


def evaluate_review(change_request: str, report: dict | None, tool_results: list[dict]) -> dict:
    context = _read_file_text(tool_results)
    report = report or {}
    findings = report.get("findings") or []

    notes = []
    verified_count = 0
    for finding in findings:
        if finding.get("verified"):
            verified_count += 1
        for evidence in finding.get("evidence") or []:
            note = evidence.get("note") or ""
            if note:
                notes.append(note)

    grounded_count = 0
    for note in notes:
        if note in context:
            grounded_count += 1
    if notes:
        faithfulness = grounded_count / len(notes)
    else:
        faithfulness = 1.0

    request_words = set(change_request.lower().split())
    summary_words = set((report.get("summary") or "").lower().split())
    shared = request_words.intersection(summary_words)
    if request_words:
        relevancy = len(shared) / len(request_words)
    else:
        relevancy = 0.0

    if findings:
        precision = verified_count / len(findings)
    else:
        precision = 1.0
    recall = 1.0 if context else 0.0

    return {
        "ragas": {
            "faithfulness": round(faithfulness, 2),
            "answer_relevancy": round(relevancy, 2),
            "context_precision": round(precision, 2),
            "context_recall": round(recall, 2),
        },
        "deepeval": {"name": "grounded_review", "success": faithfulness == 1.0 and bool(context)},
        "limitations": LIMITATIONS,
    }


def _read_file_text(tool_results: list[dict]) -> str:
    parts = []
    for item in tool_results:
        if item.get("name") != "get_file" or item.get("status") != "ok":
            continue
        output = item.get("output") or {}
        parts.append(output.get("content") or "")
    return "\n".join(parts)


def _usage(result: dict) -> dict:
    input_tokens = 0
    output_tokens = 0
    latency_ms = 0.0
    for event in result["events"]:
        if event.get("event") != "llm.response":
            continue
        input_tokens += event.get("input_tokens") or 0
        output_tokens += event.get("output_tokens") or 0
        latency_ms += event.get("latency_ms") or 0
    findings = (result.get("report") or {}).get("findings") or []
    return {
        "status": result["status"],
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "latency_ms": round(latency_ms, 2),
        "findings": len(findings),
    }


def compare_prompt_versions(workspace: Path, change_request: str) -> dict:
    from llm_toolkit.prompts import default_repository
    from llm_toolkit.review import review

    runs = []
    for version in ("1.0.0", "1.1.0"):
        rendered = default_repository().render("code_review", version, change_request=change_request)
        result = review(workspace, change_request, prompt_version=version)
        if version == "1.0.0":
            style = "zero-shot"
        else:
            style = "few-shot"
        row = {"version": version, "style": style, "has_example": "Example:" in rendered[1].content}
        row.update(_usage(result))
        runs.append(row)
    return {"runs": runs}


def compare_providers(workspace: Path, change_request: str, providers: dict) -> list[dict]:
    from llm_toolkit.review import review

    rows = []
    for name, provider in providers.items():
        result = review(workspace, change_request, provider=provider)
        rows.append({"provider": name, **_usage(result)})
    return rows
