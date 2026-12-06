import argparse
import json
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from pact import Pact, Verifier


CONSUMER = "synthetic-media-worker"
PROVIDER = "synthetic-task-api"
AUTH = "Bearer synthetic-token"
IDEMPOTENCY_KEY = "workshop-non-billable-0001"
REVIEW_ID = "00000000-0000-4000-8000-000000000001"
LIMITED_ID = "00000000-0000-4000-8000-000000000002"
SUBMIT = {"model": "mock-video", "operation": "fixture_video", "input": {"prompt": "blue square"}}


def task(state):
    return {"id": REVIEW_ID, "status": state, "outputs": [], "error_code": None,
            "created_at": "2026-12-06T00:00:00Z", "updated_at": "2026-12-06T00:00:00Z"}


class TaskConsumer:
    def __init__(self, url):
        parsed = urlsplit(url)
        if parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or parsed.username or parsed.password:
            raise ValueError("This workshop only sends requests to a local fixture")
        self.url = url.rstrip("/")

    def request(self, path, method, data=None):
        headers = {"Authorization": AUTH}
        body = None
        if data is not None:
            body = json.dumps(data).encode()
            headers.update({"Content-Type": "application/json", "Idempotency-Key": IDEMPOTENCY_KEY})
        request = Request(self.url + path, data=body, headers=headers, method=method)
        try:
            response = urlopen(request, timeout=5)
        except HTTPError as error:
            response = error
        with response:
            return response.status, response.headers, json.load(response)

    def begin(self):
        status, _, body = self.request("/v1/tasks", "POST", SUBMIT)
        if status != 202:
            raise RuntimeError(f"Fixture returned {status} when starting a task")
        return body["id"]

    def next_action(self, task_id):
        status, headers, body = self.request(f"/v1/tasks/{task_id}", "GET")
        if status == 429:
            return {"action": "poll_same_task", "task_id": task_id,
                    "delay_seconds": int(headers["Retry-After"])}
        if status == 200 and body["status"] == "needs_review" and body["id"] == task_id:
            return {"action": "keep_under_review", "task_id": task_id}
        raise RuntimeError("Response is outside this workshop's three documented interactions")


def run_consumer(directory):
    pact = Pact(CONSUMER, PROVIDER).with_specification("V4")
    (pact.upon_receiving("a submission with a stable request identity")
     .with_request("POST", "/v1/tasks")
     .with_headers({"Authorization": AUTH, "Idempotency-Key": IDEMPOTENCY_KEY})
     .with_body(SUBMIT, content_type="application/json")
     .will_respond_with(202).with_body(task("queued"), content_type="application/json"))
    (pact.upon_receiving("a read while the existing task needs review")
     .with_request("GET", f"/v1/tasks/{REVIEW_ID}").with_header("Authorization", AUTH)
     .will_respond_with(200).with_body(task("needs_review"), content_type="application/json"))
    (pact.upon_receiving("a rate-limited read of an existing task")
     .with_request("GET", f"/v1/tasks/{LIMITED_ID}").with_header("Authorization", AUTH)
     .will_respond_with(429).with_header("Retry-After", "5")
     .with_body({"error": {"code": "rate_limited", "retryable": True}}, content_type="application/json"))

    with pact.serve(addr="127.0.0.1") as mock:
        consumer = TaskConsumer(str(mock.url))
        task_id = consumer.begin()
        assert task_id == REVIEW_ID
        assert consumer.next_action(task_id) == {"action": "keep_under_review", "task_id": task_id}
        assert consumer.next_action(LIMITED_ID) == {"action": "poll_same_task", "task_id": LIMITED_ID,
                                                     "delay_seconds": 5}
    pact.write_file(directory)


@contextmanager
def provider_fixture(break_retry_header):
    class Handler(BaseHTTPRequestHandler):
        def respond(self, status, body, headers=None):
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            for name, value in (headers or {}).items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(data)

        def valid_auth(self):
            if self.headers.get("Authorization") == AUTH:
                return True
            self.respond(401, {"error": {"code": "invalid_api_key"}})
            return False

        def do_POST(self):
            if not self.valid_auth():
                return
            length = int(self.headers.get("Content-Length", "0"))
            data = json.loads(self.rfile.read(length)) if length else None
            if self.path != "/v1/tasks" or self.headers.get("Idempotency-Key") != IDEMPOTENCY_KEY or data != SUBMIT:
                self.respond(400, {"error": {"code": "invalid_input"}})
                return
            self.respond(202, task("queued"))

        def do_GET(self):
            if not self.valid_auth():
                return
            if self.path == f"/v1/tasks/{REVIEW_ID}":
                self.respond(200, task("needs_review"))
            elif self.path == f"/v1/tasks/{LIMITED_ID}":
                headers = {} if break_retry_header else {"Retry-After": "5"}
                self.respond(429, {"error": {"code": "rate_limited", "retryable": True}}, headers)
            else:
                self.respond(404, {"error": {"code": "not_found"}})

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as service:
        thread = Thread(target=service.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{service.server_port}"
        finally:
            service.shutdown()
            thread.join()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--break-retry-header", action="store_true", help="Deliberately omit the fixture Retry-After header.")
    parser.add_argument("--contract-dir", type=Path, help="Optionally keep the generated Pact JSON in this directory.")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="pact-async-rest-") as temporary:
        directory = args.contract_dir or Path(temporary)
        directory.mkdir(parents=True, exist_ok=True)
        run_consumer(directory)
        with provider_fixture(args.break_retry_header) as provider:
            Verifier(PROVIDER, host="127.0.0.1").add_source(directory).add_transport(url=provider).verify()
        print("Three Pact V4 interactions verified against the loopback fixture.")


if __name__ == "__main__":
    main()
