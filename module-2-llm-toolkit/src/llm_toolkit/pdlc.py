import json
from pathlib import Path

from llm_toolkit.loop import run_loop
from llm_toolkit.prompts import default_repository
from llm_toolkit.provider import ScriptedProvider
from llm_toolkit.schemas import ProductReview, SchemaError, parse_product
from llm_toolkit.types import Completion, Message, Usage


class ProductScript(ScriptedProvider):
    def __init__(self):
        super().__init__([])
        self.model = "scripted-pdlc"

    def complete(self, messages: list[Message], *, tools: list | None = None) -> Completion:
        del tools
        self.calls += 1
        note = ""
        for message in reversed(messages):
            if message.role == "user":
                note = message.content
                break
        gaps = [] if "success metric" in note.lower() else ["The note has no success metric."]
        payload = {"summary": "Reviewed the product note.", "gaps": gaps, "ready": not gaps}
        return Completion(content=json.dumps(payload), usage=Usage(input_tokens=8, output_tokens=12), model=self.model)


def review_product(note: str, provider=None) -> dict:
    provider = provider or ProductScript()
    messages = default_repository().render("product_review", "1.0.0", note=note)
    outcome = run_loop(provider, [], messages, workspace=Path("."))
    report = None
    schema_error = None
    if outcome["status"] == "finished" and outcome["text"]:
        try:
            report = parse_product(outcome["text"])
        except SchemaError as exc:
            schema_error = str(exc)
    return {
        "status": outcome["status"],
        "report": report.model_dump() if report else None,
        "schema_error": schema_error,
        "events": outcome["events"],
    }
