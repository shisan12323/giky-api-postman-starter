import json
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


fixture = Path(sys.argv[1])
base = "http://127.0.0.1:8175"
auth = {"Authorization": "Bearer mock-token"}
key = {"Idempotency-Key": "mock-task-1234", "Content-Type": "application/json", **auth}
body = {"model": "mock-video", "operation": "fixture_video", "input": {"prompt": "blue square"}}
task_id = "27165f11-74c3-45da-8043-7f0fced53140"
task_path = f"/v1/tasks/{task_id}"
checks = 0


def call(path, expected_status, *, method="GET", data=None, headers=None, code=None, stage=None, retry=None):
    global checks
    url = base + path
    payload = (json.dumps(data).encode() if data is not None else None)
    try:
        result = urlopen(Request(url, data=payload, headers=headers or {}, method=method), timeout=5)
    except HTTPError as error:
        result = error
    with result:
        result_bytes = result.read()
        if result.status != expected_status:
            raise RuntimeError(f"{method} {path}: wanted {expected_status}, got {result.status}, {result_bytes[:500]!r}")
        contents = json.loads(result_bytes) if result_bytes else {}
        if code:
            assert contents["error"]["code"] == code, contents
        if stage:
            assert contents["id"] == task_id and contents["status"] == stage, contents
            assert contents["billed_usd"] is None and contents["error_code"] is None
        if retry:
            assert result.headers["Retry-After"] == retry
            assert contents["error"]["retryable"] is True
        checks += 1
        return contents


stubs = json.loads((fixture / "gikyapi.com-async-v1-stubs.json").read_text())
call("/__admin/mappings/import", 200, method="POST", data=stubs,
     headers={"Content-Type": "application/json"})
loaded = call("/__admin/mappings", 200)
assert len(loaded["mappings"]) == len(stubs["mappings"])
call("/v1/tasks", 401, method="POST", data=body, code="invalid_api_key")
call(task_path, 401, headers={"Authorization": "Bearer bogus"}, code="invalid_api_key")
call(task_path, 404, headers=auth, code="not_found")
call("/v1/tasks", 400, method="POST", data=body, headers=auth, code="invalid_input")
call("/v1/tasks", 202, method="POST", data=body, headers=key, stage="queued")
call("/v1/tasks", 202, method="POST", data=body, headers=key, stage="queued")
call("/v1/tasks", 409, method="POST", data={**body, "input": {"prompt": "green square"}},
     headers=key, code="idempotency_conflict")
call(task_path, 429, headers={**auth, "X-Mock-Outcome": "rate-limit"}, code="rate_limited", retry="5")
call(task_path, 503, headers={**auth, "X-Mock-Outcome": "unavailable"}, code="service_unavailable")
call(task_path, 200, headers=auth, stage="needs_review")
data = call(task_path, 200, headers=auth, stage="succeeded")
assert data["outputs"] == ["https://example.invalid/giky-synthetic-output.mp4"]
call(task_path, 200, headers=auth, stage="succeeded")
call("/v1/tasks", 202, method="POST", data=body, headers=key, stage="queued")
print(f"{checks} WireMock loopback checks passed. No requests to Giky or a media provider.")
