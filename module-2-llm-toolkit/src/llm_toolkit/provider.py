from llm_toolkit.types import Completion, Message


class ProviderError(Exception):
    pass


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
