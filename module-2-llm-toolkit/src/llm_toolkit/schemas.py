import json
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError


class SchemaError(Exception):
    pass


class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str
    note: str


class Finding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    severity: Literal["info", "low", "medium", "high"]
    summary: str
    evidence: list[Evidence] = Field(default_factory=list)
    verified: bool


class ProductReview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: str
    gaps: list[str]
    ready: bool


class ReviewReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: str
    findings: list[Finding]
    missing_coverage: list[str]
    unverified_claims: list[str]


_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)


def parse_product(text: str) -> ProductReview:
    return _parse(text, ProductReview)


def parse_review(text: str) -> ReviewReport:
    return _parse(text, ReviewReport)


def _parse(text: str, model: type[BaseModel]):
    fenced = _FENCE.search(text)
    payload = fenced.group(1).strip() if fenced else text.strip()
    start = payload.find("{")
    end = payload.rfind("}")
    if start != -1 and end > start:
        payload = payload[start : end + 1]
    try:
        data = json.loads(payload)
    except json.JSONDecodeError as exc:
        raise SchemaError(f"The model response is not JSON: {exc.msg}.") from exc
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        raise SchemaError(f"The JSON does not match {model.__name__}: {exc}") from exc
