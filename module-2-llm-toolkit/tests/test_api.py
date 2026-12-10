import json
import threading
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from llm_toolkit.api import serve


def test_a_review_stays_available_under_its_session(sample_repo):
    server = serve(sample_repo, port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address[:2]
    base = f"http://{host}:{port}"
    try:
        page = urlopen(base + "/")
        assert b"Code review" in page.read()
        created = urlopen(
            Request(
                base + "/reviews",
                data=json.dumps({"change_request": "Review the discount logic in billing.py."}).encode(),
                headers={"Content-Type": "application/json"},
            )
        )
        body = json.loads(created.read())
        saved = json.loads(urlopen(base + "/reviews/" + body["session_id"]).read())
        assert saved["session_id"] == body["session_id"]
        assert saved["report"]["findings"][0]["verified"] is True
        try:
            urlopen(base + "/reviews/missing")
        except HTTPError as exc:
            assert exc.code == 404
        else:
            raise AssertionError("An unknown session should be rejected.")
    finally:
        server.shutdown()
