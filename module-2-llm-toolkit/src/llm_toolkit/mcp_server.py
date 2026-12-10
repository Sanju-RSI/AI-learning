from pathlib import Path

from mcp.server.mcpserver import MCPServer

from llm_toolkit.prompts import default_repository
from llm_toolkit.schemas import SchemaError, parse_review
from llm_toolkit.tools import developer_tools, execute

READ_ONLY = ("search_code", "get_file")


def build_server(workspace: Path) -> MCPServer:
    server = MCPServer("llm-toolkit", instructions="Prompt list, JSON check, and read-only file tools. run_tests is not exposed.")
    tools = [tool for tool in developer_tools(workspace) if tool.name in READ_ONLY]

    @server.tool(description="List the versioned prompts shared by the SDLC and PDLC apps.")
    def list_prompts() -> list[dict]:
        return [{"name": template.name, "version": template.version} for template in default_repository().templates()]

    @server.tool(description="Check that a review response matches the Pydantic schema.")
    def validate_review(text: str) -> dict:
        try:
            report = parse_review(text)
        except SchemaError as exc:
            return {"ok": False, "error": str(exc)}
        return {"ok": True, "summary": report.summary}

    @server.tool(description="Search files inside the workspace.")
    def search_code(query: str, path: str | None = None) -> dict:
        arguments = {"query": query, "path": path} if path else {"query": query}
        return execute(tools, workspace, "search_code", arguments)

    @server.tool(description="Read one file inside the workspace.")
    def get_file(path: str) -> dict:
        return execute(tools, workspace, "get_file", {"path": path})

    server.calls = {"list_prompts": list_prompts, "validate_review": validate_review, "search_code": search_code, "get_file": get_file}
    return server


def main() -> None:
    workspace = Path(__file__).resolve().parents[2] / "sample_repo"
    build_server(workspace).run()


if __name__ == "__main__":
    main()
