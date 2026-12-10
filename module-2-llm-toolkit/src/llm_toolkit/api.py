import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from uuid import uuid4

from llm_toolkit.review import review

_PAGE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Code review</title>
  <style>
    body { font-family: sans-serif; margin: 2rem auto; max-width: 42rem; }
    textarea { width: 100%; min-height: 6rem; }
    pre { white-space: pre-wrap; background: #f4f4f5; padding: 1rem; }
  </style>
</head>
<body>
  <h1>Code review</h1>
  <form id="review">
    <textarea name="change_request">Review the discount logic in billing.py.</textarea>
    <p><button type="submit">Run review</button></p>
  </form>
  <pre id="result">No session yet.</pre>
  <script>
    const result = document.querySelector("#result");
    document.querySelector("#review").addEventListener("submit", async (event) => {
      event.preventDefault();
      const change_request = new FormData(event.target).get("change_request");
      const created = await fetch("/reviews", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({change_request}),
      });
      const session = await created.json();
      if (!created.ok) {
        result.textContent = session.error || "The review failed.";
        return;
      }
      const saved = await fetch("/reviews/" + session.session_id);
      const body = await saved.json();
      result.textContent = JSON.stringify(body, null, 2);
    });
  </script>
</body>
</html>
"""


def serve(workspace: Path, host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    sessions: dict[str, dict] = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path in ("/", "/index.html"):
                body = _PAGE.encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if self.path.startswith("/reviews/"):
                session_id = self.path.removeprefix("/reviews/").split("?", 1)[0]
                saved = sessions.get(session_id)
                if saved is None:
                    self._json(404, {"error": "Unknown session."})
                    return
                self._json(200, saved)
                return
            self._json(404, {"error": "Not found."})

        def do_POST(self):
            if self.path != "/reviews":
                self._json(404, {"error": "Not found."})
                return
            length = int(self.headers.get("Content-Length", "0") or 0)
            try:
                payload = json.loads(self.rfile.read(length) or b"{}")
            except json.JSONDecodeError:
                self._json(400, {"error": "The body is not JSON."})
                return
            change_request = str(payload.get("change_request") or "").strip()
            if not change_request:
                self._json(400, {"error": "change_request is required."})
                return
            session_id = uuid4().hex[:12]
            saved = {"session_id": session_id, **review(workspace, change_request)}
            sessions[session_id] = saved
            self._json(200, saved)

        def log_message(self, format, *args):
            return

        def _json(self, status: int, payload: dict):
            body = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer((host, port), Handler)
    server.sessions = sessions
    return server


def main() -> None:
    root = Path(__file__).resolve().parents[2] / "sample_repo"
    server = serve(root)
    host, port = server.server_address[:2]
    print(f"http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
