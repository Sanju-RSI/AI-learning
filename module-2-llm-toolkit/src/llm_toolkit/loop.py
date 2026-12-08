import json

from llm_toolkit.provider import ProviderError, complete_with_retry
from llm_toolkit.tools import Tool, execute
from llm_toolkit.types import Message


def estimate_tokens(messages: list[Message]) -> int:
    def units(text: str) -> int:
        return max(1, (len(text) + 3) // 4) if text else 0

    return sum(
        units(message.content or "") + sum(units(call.name + json.dumps(call.arguments)) for call in message.tool_calls)
        for message in messages
    )


def run_loop(provider, tools: list[Tool], messages: list[Message], *, workspace, max_iterations: int = 4, max_context_tokens: int = 8000) -> dict:
    events = []
    tool_results = []
    for iteration in range(1, max_iterations + 1):
        estimated = estimate_tokens(messages)
        if estimated > max_context_tokens:
            events.append({"event": "stopped", "reason": "context_limit", "estimated_tokens": estimated})
            return _outcome("context_limit", messages, tool_results, events, iteration - 1)
        try:
            completion = complete_with_retry(provider, messages, tools=tools)
        except ProviderError as exc:
            events.append({"event": "llm.error", "error": str(exc), "retryable": exc.retryable})
            return _outcome("error", messages, tool_results, events, iteration - 1, error=str(exc))
        events.append(
            {
                "event": "llm.response",
                "model": completion.model,
                "latency_ms": round(completion.latency_ms, 2),
                "input_tokens": completion.usage.input_tokens,
                "output_tokens": completion.usage.output_tokens,
                "tool_calls": [call.name for call in completion.tool_calls],
            }
        )
        messages.append(Message(role="assistant", content=completion.content, tool_calls=completion.tool_calls))
        if not completion.tool_calls:
            events.append({"event": "stopped", "reason": "finished"})
            return _outcome("finished", messages, tool_results, events, iteration, completion.content)
        for call in completion.tool_calls:
            result = execute(tools, workspace, call.name, call.arguments)
            tool_results.append(result)
            events.append({"event": "tool", "tool": call.name, "status": result["status"]})
            messages.append(Message(role="tool", name=call.name, tool_call_id=call.id, content=json.dumps(result)))
    events.append({"event": "stopped", "reason": "max_iterations"})
    return _outcome("max_iterations", messages, tool_results, events, max_iterations)


def _outcome(status: str, messages, tool_results, events, iterations: int, text: str = "", error: str | None = None) -> dict:
    return {
        "status": status,
        "text": text,
        "messages": messages,
        "tool_results": tool_results,
        "events": events,
        "iterations": iterations,
        "error": error,
    }
