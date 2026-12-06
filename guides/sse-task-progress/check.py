import json
import sys
import threading
from contextlib import contextmanager
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from progress import prune, record, serve


@contextmanager
def running(path):
    server = serve(path)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def http(base, path, cursor=None):
    headers = {} if cursor is None else {"Last-Event-ID": str(cursor)}
    request = Request(base + path, headers=headers)
    with urlopen(request, timeout=3) as response:
        return response.headers.get_content_type(), response.read().decode()


def sse(base, cursor=None):
    content_type, body = http(base, "/events", cursor)
    assert content_type == "text/event-stream"
    events = []
    for frame in body.strip().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in frame.splitlines())
        if "id" in fields:
            data = json.loads(fields["data"])
            assert data["seq"] == int(fields["id"])
            events.append((fields["event"], data["seq"], data["status"]))
    return events


path = Path(sys.argv[1])
assert not path.exists(), "Use a new path for the synthetic SQLite database"
checks = {}

with running(path) as base:
    assert record(path, "fixture-1", "queued") == 1
    assert sse(base) == [("progress", 1, "queued")]
    checks["initial_cursor"] = 1

    assert record(path, "fixture-1", "queued") == 1
    assert sse(base, 1) == []
    checks["duplicate_event_count"] = 0

    assert record(path, "fixture-2", "running") == 2
    assert record(path, "fixture-3", "succeeded") == 3

with running(path) as base:
    replay = sse(base, 1)
    assert replay == [("progress", 2, "running"), ("progress", 3, "succeeded")]
    checks["reconnect_after_server_restart"] = replay

    prune(path, keep_from=3)
    expired_cursor = sse(base, 1)
    assert expired_cursor == [("snapshot", 3, "succeeded")]
    checks["resume_after_retention_gap"] = expired_cursor

    future_cursor = sse(base, 999)
    assert future_cursor == [("snapshot", 3, "succeeded")]
    checks["resume_after_future_cursor"] = future_cursor

    _, body = http(base, "/snapshot")
    assert json.loads(body) == {"seq": 3, "status": "succeeded"}
    checks["http_snapshot_fallback"] = json.loads(body)

    try:
        sse(base, "invalid")
    except HTTPError as error:
        assert error.code == 400
        checks["malformed_cursor_http"] = error.code
    else:
        raise AssertionError("Expected HTTP 400 for malformed cursor.")

    assert record(path, "fixture-2", "running") == 2
    assert sse(base, 3) == []
    checks["old_duplicate_after_retention"] = "ignored"

print(json.dumps({"checks": checks, "synthetic": True, "external_requests": 0}, indent=2))
