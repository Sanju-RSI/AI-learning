import re

from pydantic import BaseModel

from llm_toolkit.types import Message

_PLACEHOLDER = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")


class PromptError(Exception):
    pass


class PromptTemplate(BaseModel):
    name: str
    version: str
    system: str
    user: str


class PromptRepository:
    def __init__(self) -> None:
        self._templates: dict[tuple[str, str], PromptTemplate] = {}

    def register(self, template: PromptTemplate) -> None:
        self._templates[(template.name, template.version)] = template

    def templates(self) -> list[PromptTemplate]:
        return list(self._templates.values())

    def render(self, name: str, version: str, **variables: str) -> list[Message]:
        try:
            template = self._templates[(name, version)]
        except KeyError as exc:
            raise PromptError(f"Unknown prompt {name}@{version}.") from exc
        return [
            Message(role="system", content=_fill(template.system, variables)),
            Message(role="user", content=_fill(template.user, variables)),
        ]


def _fill(template: str, variables: dict[str, str]) -> str:
    missing = sorted(set(_PLACEHOLDER.findall(template)) - set(variables))
    if missing:
        raise PromptError(f"Missing prompt variables: {', '.join(missing)}.")

    def replace(match: re.Match[str]) -> str:
        return variables[match.group(1)]

    return _PLACEHOLDER.sub(replace, template)


_RULES = (
    "You review code. Use tools before you claim what a file says. "
    "Do not claim that tests passed unless a tool ran them. "
    "When you finish, reply with JSON only: "
    '{"summary": "...", "findings": [], "missing_coverage": [], "unverified_claims": []}'
)


def default_repository() -> PromptRepository:
    repository = PromptRepository()
    repository.register(
        PromptTemplate(
            name="code_review",
            version="1.0.0",
            system=_RULES,
            user="Review this change request:\n\n{change_request}",
        )
    )
    repository.register(
        PromptTemplate(
            name="code_review",
            version="1.1.0",
            system=_RULES,
            user=(
                "Example: quote a line the tool returned. "
                "Do not say the tests passed if you did not run them.\n\n"
                "Review this change request:\n\n{change_request}"
            ),
        )
    )
    repository.register(
        PromptTemplate(
            name="product_review",
            version="1.0.0",
            system=(
                "You review a product note for the PDLC app. "
                "Reply with JSON only: "
                '{"summary": "...", "gaps": [], "ready": false}'
            ),
            user="Product note:\n\n{note}",
        )
    )
    return repository
