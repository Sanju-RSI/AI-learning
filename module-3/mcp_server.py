# Expose the same retrieval as one MCP tool that returns citations.

import sys

from mcp.server.mcpserver import MCPServer

from benchmark import load_store
from cite import citation
from hybrid import hybrid_search
from store import MemoryStore


def build_server(store: MemoryStore) -> MCPServer:
    server = MCPServer("rag", instructions="Search stored document chunks and return a source citation for each hit.")

    @server.tool(description="Return the closest chunks with the source file and character location.")
    def search_docs(query: str, k: int = 2) -> list[dict]:
        rows = []
        for hit in hybrid_search(store, query, k=k, rerank=True):
            rows.append({
                "source": hit.source,
                "start": hit.start,
                "end": hit.end,
                "text": hit.text,
                "citation": citation(hit),
            })
        return rows

    server.calls = {"search_docs": search_docs}
    return server


def main() -> None:
    server = build_server(load_store())
    if "--serve" in sys.argv:
        server.run()
        return
    found = server.calls["search_docs"]("How many days of annual leave?", 1)
    print(found[0]["citation"])
    print(found[0]["text"])


if __name__ == "__main__":
    main()
