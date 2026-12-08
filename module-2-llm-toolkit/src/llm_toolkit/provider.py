import json
import time
from typing import Any

from llm_toolkit.types import Completion, Message, ToolCall, Usage


class ProviderError(Exception):
    def __init__(self, message: str, *, retryable: bool = False):
        super().__init__(message)
        self.retryable = retryable


class ScriptedProvider:
    name = "scripted"

    def __init__(self, steps: list[Completion | Exception]):
        self.steps = list(steps)
        self.calls = 0

    def complete(self, messages: list[Message], *, tools: list | None = None) -> Completion:
        del messages, tools
        self.calls += 1
        if not self.steps:
            raise ProviderError("ScriptedProvider ran out of steps.")
        step = self.steps.pop(0)
        if isinstance(step, Exception):
            raise step
        return step


class OllamaProvider:
    name = "ollama"

    def __init__(self, model: str, host: str = "http://127.0.0.1:11434", client: Any | None = None):
        self.model = model
        self.host = host
        self.client = client

    def complete(self, messages: list[Message], *, tools: list | None = None) -> Completion:
        client = self.client
        if client is None:
            from ollama import Client

            client = Client(host=self.host)
        try:
            response = client.chat(
                model=self.model,
                messages=[_ollama_message(message) for message in messages],
                tools=[_ollama_tool(tool) for tool in tools] if tools else None,
            )
        except ProviderError:
            raise
        except Exception as exc:
            text = str(exc).lower()
            retryable = any(token in text for token in ("timeout", "timed out", "connection"))
            raise ProviderError(str(exc), retryable=retryable) from exc
        message = response.message
        tool_calls = []
        for index, call in enumerate(getattr(message, "tool_calls", None) or []):
            function = call.function
            arguments = function.arguments or {}
            if isinstance(arguments, str):
                arguments = json.loads(arguments) if arguments else {}
            tool_calls.append(ToolCall(id=f"call-{index + 1}", name=function.name, arguments=arguments))
        return Completion(
            content=message.content or "",
            tool_calls=tool_calls,
            usage=Usage(
                input_tokens=int(getattr(response, "prompt_eval_count", 0) or 0),
                output_tokens=int(getattr(response, "eval_count", 0) or 0),
            ),
            model=getattr(response, "model", None) or self.model,
            finish_reason="tool_calls" if tool_calls else "stop",
        )


def complete_with_retry(provider, messages: list[Message], *, tools: list | None = None, attempts: int = 2) -> Completion:
    last_error: ProviderError | None = None
    for attempt in range(1, attempts + 1):
        started = time.perf_counter()
        try:
            completion = provider.complete(messages, tools=tools)
        except ProviderError as exc:
            last_error = exc
            if not exc.retryable or attempt == attempts:
                raise
            continue
        return completion.model_copy(update={"latency_ms": (time.perf_counter() - started) * 1000})
    raise ProviderError(str(last_error) if last_error else "The model call failed.", retryable=True)


def _ollama_message(message: Message) -> dict[str, Any]:
    payload: dict[str, Any] = {"role": message.role, "content": message.content}
    if message.role == "tool" and message.name:
        payload["tool_name"] = message.name
    if message.tool_calls:
        payload["tool_calls"] = [
            {"function": {"name": call.name, "arguments": call.arguments}} for call in message.tool_calls
        ]
    return payload


def _ollama_tool(tool) -> dict[str, Any]:
    schema = tool.input_model.model_json_schema()
    schema.pop("title", None)
    return {
        "type": "function",
        "function": {"name": tool.name, "description": tool.description, "parameters": schema},
    }
