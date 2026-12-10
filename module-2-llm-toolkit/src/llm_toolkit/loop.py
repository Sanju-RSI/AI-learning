import json

from llm_toolkit.observe import Tracer, log_event
from llm_toolkit.provider import ProviderError, complete_with_retry
from llm_toolkit.tools import Tool, execute
from llm_toolkit.types import Message


def estimate_tokens(messages: list[Message]) -> int:
    total = 0
    for message in messages:
        total += _token_count(message.content or "")
        for call in message.tool_calls:
            total += _token_count(call.name + json.dumps(call.arguments))
    return total


def _token_count(text: str) -> int:
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


def run_loop(provider, tools: list[Tool], messages: list[Message], *, workspace, max_iterations: int = 4, max_context_tokens: int = 8000) -> dict:
    events = []
    tool_results = []
    tracer = Tracer()
    for iteration in range(1, max_iterations + 1):
        estimated = estimate_tokens(messages)
        if estimated > max_context_tokens:
            events.append({"event": "stopped", "reason": "context_limit", "estimated_tokens": estimated})
            log_event("stopped", reason="context_limit", estimated_tokens=estimated)
            return _outcome("context_limit", messages, tool_results, events, iteration - 1, tracer)
        try:
            completion = complete_with_retry(provider, messages, tools=tools)
        except ProviderError as exc:
            events.append({"event": "llm.error", "error": str(exc), "retryable": exc.retryable})
            log_event("llm.error", error=str(exc), retryable=exc.retryable)
            return _outcome("error", messages, tool_results, events, iteration - 1, tracer, error=str(exc))
        tool_names = []
        for call in completion.tool_calls:
            tool_names.append(call.name)
        _record(
            events,
            tracer,
            event="llm.response",
            model=completion.model,
            latency_ms=round(completion.latency_ms, 2),
            input_tokens=completion.usage.input_tokens,
            output_tokens=completion.usage.output_tokens,
            tool_calls=tool_names,
        )
        messages.append(Message(role="assistant", content=completion.content, tool_calls=completion.tool_calls))
        if not completion.tool_calls:
            events.append({"event": "stopped", "reason": "finished"})
            log_event("stopped", reason="finished")
            return _outcome("finished", messages, tool_results, events, iteration, tracer, completion.content)
        for call in completion.tool_calls:
            result = execute(tools, workspace, call.name, call.arguments)
            tool_results.append(result)
            _record(events, tracer, event="tool", tool=call.name, status=result["status"])
            messages.append(Message(role="tool", name=call.name, tool_call_id=call.id, content=json.dumps(result)))
    events.append({"event": "stopped", "reason": "max_iterations"})
    log_event("stopped", reason="max_iterations")
    return _outcome("max_iterations", messages, tool_results, events, max_iterations, tracer)


def _record(events, tracer, **fields) -> None:
    events.append(fields)
    log_event(**fields)
    name = fields["event"]
    if name not in ("llm.response", "tool"):
        return
    details = {}
    for key, value in fields.items():
        if key != "event":
            details[key] = value
    tracer.span(name, **details)


def _outcome(status: str, messages, tool_results, events, iterations: int, tracer: Tracer, text: str = "", error: str | None = None) -> dict:
    return {
        "status": status,
        "text": text,
        "messages": messages,
        "tool_results": tool_results,
        "events": events,
        "iterations": iterations,
        "error": error,
        "trace": tracer.export(),
    }
