import os
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

SKIP_DIRECTORIES = {".git", "venv", ".venv", "__pycache__", ".pytest_cache"}


class OutsideWorkspace(Exception):
    pass


class ToolTimeout(Exception):
    pass


class SearchInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=1)
    path: str | None = None


class GetFileInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str = Field(min_length=1)


class RunTestsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirm: bool
    path: str | None = None
    timeout_seconds: float = Field(default=20, gt=0, le=60)


@dataclass
class Tool:
    name: str
    description: str
    input_model: type[BaseModel]
    handler: Callable[[BaseModel], dict[str, Any]]
    path_field: str | None = None


def ensure_inside(workspace: Path, raw: str) -> Path:
    root = workspace.resolve()
    candidate = Path(raw)
    if not candidate.is_absolute():
        candidate = root / candidate
    resolved = candidate.resolve()
    if not resolved.is_relative_to(root):
        raise OutsideWorkspace(f"{raw} is outside the workspace.")
    return resolved


def execute(tools: list[Tool], workspace: Path, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    tool = _find_tool(tools, name)
    if tool is None:
        return _result(name, "rejected", error=f"Unknown tool {name}.")
    try:
        args = tool.input_model.model_validate(arguments)
    except ValidationError as exc:
        return _result(name, "rejected", error=_validation_message(exc))
    if tool.path_field:
        raw = getattr(args, tool.path_field, None)
        if isinstance(raw, str) and raw.strip():
            try:
                ensure_inside(workspace, raw.strip())
            except OutsideWorkspace as exc:
                return _result(name, "rejected", error=str(exc))
    if getattr(args, "confirm", True) is not True:
        return _result(name, "rejected", error="confirm must be true before this tool runs.")
    attempts = 2
    for attempt in range(1, attempts + 1):
        try:
            output = tool.handler(args)
        except FileNotFoundError as exc:
            return _result(name, "error", error=str(exc))
        except OutsideWorkspace as exc:
            return _result(name, "rejected", error=str(exc))
        except ToolTimeout as exc:
            if attempt == attempts:
                return _result(name, "error", error=str(exc))
            continue
        return _result(name, "ok", output=output)
    return _result(name, "error", error="The tool failed.")


def developer_tools(workspace: Path) -> list[Tool]:
    root = workspace.resolve()

    def search(args: SearchInput) -> dict[str, Any]:
        start = ensure_inside(root, args.path) if args.path else root
        if not start.exists():
            raise FileNotFoundError(args.path or str(root))
        needle = args.query.casefold()
        matches = []
        for path in _files(start):
            try:
                lines = path.read_text(encoding="utf-8").splitlines()
            except UnicodeDecodeError:
                continue
            for number, line in enumerate(lines, start=1):
                if needle in line.casefold():
                    matches.append({"path": path.relative_to(root).as_posix(), "line": number, "text": line.strip()[:200]})
                    if len(matches) >= 20:
                        return {"matches": matches}
        return {"matches": matches}

    def get_file(args: GetFileInput) -> dict[str, str]:
        path = ensure_inside(root, args.path)
        if not path.is_file():
            raise FileNotFoundError(args.path)
        return {"path": path.relative_to(root).as_posix(), "content": path.read_text(encoding="utf-8")}

    def run_tests(args: RunTestsInput) -> dict[str, Any]:
        target = ensure_inside(root, args.path) if args.path else root
        if not target.exists():
            raise FileNotFoundError(args.path or str(root))
        try:
            completed = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "pytest",
                    "-q",
                    "-p",
                    "no:cacheprovider",
                    "--rootdir",
                    str(root),
                    "--override-ini",
                    "pythonpath=.",
                    "--override-ini",
                    "testpaths=",
                    str(target),
                ],
                cwd=str(root),
                capture_output=True,
                text=True,
                timeout=args.timeout_seconds,
            )
        except subprocess.TimeoutExpired as exc:
            raise ToolTimeout(f"Tests timed out after {args.timeout_seconds:g} seconds.") from exc
        output = ((completed.stdout or "") + (completed.stderr or "")).strip()
        return {"passed": completed.returncode == 0, "returncode": completed.returncode, "output": output[-2000:]}

    return [
        Tool("search_code", "Find a text query in workspace files.", SearchInput, search, path_field="path"),
        Tool("get_file", "Read one file inside the workspace.", GetFileInput, get_file, path_field="path"),
        Tool("run_tests", "Run pytest in the workspace after confirm is true.", RunTestsInput, run_tests, path_field="path"),
    ]


def _files(start: Path):
    if start.is_file():
        yield start
        return
    for directory, dirnames, filenames in os.walk(start):
        dirnames[:] = [name for name in dirnames if name not in SKIP_DIRECTORIES]
        for filename in filenames:
            if filename.endswith((".py", ".md", ".txt", ".json")):
                yield Path(directory) / filename


def _find_tool(tools: list[Tool], name: str) -> Tool | None:
    for tool in tools:
        if tool.name == name:
            return tool
    return None


def _validation_message(exc: ValidationError) -> str:
    first = exc.errors()[0]
    location = ".".join(str(part) for part in first["loc"])
    if not location:
        return first["msg"]
    return f"{location}: {first['msg']}"


def _result(name: str, status: str, output: dict | None = None, error: str | None = None) -> dict[str, Any]:
    return {"name": name, "status": status, "output": output, "error": error}
