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


def _retryable(exc: Exception) -> bool:
    text = str(exc).lower()
    for token in ("timeout", "timed out", "connection", "rate limit", "429"):
        if token in text:
            return True
    return False


class OllamaProvider:
    name = "ollama"

    def __init__(self, model: str, host: str = "http://127.0.0.1:11434", client: Any | None = None, temperature: float = 0):
        self.model = model
        self.host = host
        self.client = client
        self.temperature = temperature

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
                options={"temperature": self.temperature},
            )
        except ProviderError:
            raise
        except Exception as exc:
            raise ProviderError(str(exc), retryable=_retryable(exc)) from exc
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


class ClaudeProvider:
    name = "claude"

    def __init__(self, model: str = "claude-sonnet-4-5", api_key: str | None = None, client: Any | None = None, temperature: float = 0):
        self.model = model
        self.api_key = api_key
        self.client = client
        self.temperature = temperature

    def complete(self, messages: list[Message], *, tools: list | None = None, stream: bool = False) -> Completion:
        client = self.client
        if client is None:
            try:
                import anthropic
            except ImportError as exc:
                raise ProviderError("Install anthropic and set ANTHROPIC_API_KEY to call Claude.") from exc
            client = anthropic.Anthropic(api_key=self.api_key)
        system = "\n".join(message.content for message in messages if message.role == "system")
        kwargs = {
            "model": self.model,
            "max_tokens": 1024,
            "temperature": self.temperature,
            "system": system,
            "messages": [_claude_message(message) for message in messages if message.role != "system"],
            "tools": [_claude_tool(tool) for tool in tools] if tools else [],
        }
        try:
            if stream:
                with client.messages.stream(**kwargs) as handle:
                    for _piece in handle.text_stream:
                        pass
                    response = handle.get_final_message()
            else:
                response = client.messages.create(**kwargs)
        except ProviderError:
            raise
        except Exception as exc:
            raise ProviderError(str(exc), retryable=_retryable(exc)) from exc
        return _completion_from_claude(response, self.model)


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


def _claude_message(message: Message) -> dict[str, Any]:
    if message.role == "tool":
        return {
            "role": "user",
            "content": [{"type": "tool_result", "tool_use_id": message.tool_call_id or "", "content": message.content}],
        }
    if message.tool_calls:
        content = [{"type": "tool_use", "id": call.id, "name": call.name, "input": call.arguments} for call in message.tool_calls]
        return {"role": "assistant", "content": content}
    return {"role": message.role, "content": message.content}


def _claude_tool(tool) -> dict[str, Any]:
    schema = tool.input_model.model_json_schema()
    schema.pop("title", None)
    return {"name": tool.name, "description": tool.description, "input_schema": schema}


def _completion_from_claude(response: Any, model: str) -> Completion:
    text = []
    tool_calls = []
    for block in getattr(response, "content", None) or []:
        if getattr(block, "type", "") == "tool_use":
            tool_calls.append(ToolCall(id=block.id, name=block.name, arguments=dict(block.input or {})))
        elif getattr(block, "text", None):
            text.append(block.text)
    usage = getattr(response, "usage", None)
    return Completion(
        content="".join(text),
        tool_calls=tool_calls,
        usage=Usage(
            input_tokens=int(getattr(usage, "input_tokens", 0) or 0),
            output_tokens=int(getattr(usage, "output_tokens", 0) or 0),
        ),
        model=getattr(response, "model", None) or model,
        finish_reason="tool_calls" if tool_calls else "stop",
    )


def _ollama_tool(tool) -> dict[str, Any]:
    schema = tool.input_model.model_json_schema()
    schema.pop("title", None)
    return {
        "type": "function",
        "function": {"name": tool.name, "description": tool.description, "parameters": schema},
    }
