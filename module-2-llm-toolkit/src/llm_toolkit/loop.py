import json
import time

from llm_toolkit.tools import Tool, execute
from llm_toolkit.types import Message


def run_loop(provider, tools: list[Tool], messages: list[Message], *, workspace, max_iterations: int = 4) -> dict:
    events = []
    tool_results = []
    for iteration in range(1, max_iterations + 1):
        started = time.perf_counter()
        completion = provider.complete(messages, tools=tools)
        events.append(
            {
                "event": "llm.response",
                "model": completion.model,
                "latency_ms": round((time.perf_counter() - started) * 1000, 2),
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


def _outcome(status: str, messages, tool_results, events, iterations: int, text: str = "") -> dict:
    return {
        "status": status,
        "text": text,
        "messages": messages,
        "tool_results": tool_results,
        "events": events,
        "iterations": iterations,
    }
