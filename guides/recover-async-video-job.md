# Recover an asynchronous video job without starting it twice

A submission timeout leaves two possibilities. The server may have created the job before the connection dropped, or the request may have failed before it reached the server. Starting a new job immediately can create a second charge.

The examples here use [Giky API’s documented task protocol](https://gikyapi.com/docs/) and synthetic responses. You can run the example without a key, payment method, network connection, or generated video.

## Keep a record before sending the request

Save your internal job ID, the serialized request body, and the idempotency key before the first submit. Keep the key tied to the logical job rather than to the HTTP attempt. If the request times out before you receive a task ID, retain the original body and key for recovery. After a 202 response, persist the response’s task ID and use it for status queries.

In a paid integration, `POST /v1/tasks` requires a Bearer key and an `Idempotency-Key`. Apply a budget limit before calling it. Ask the user to initiate a separate job when they intentionally change the inputs. Keep API credentials out of application logs and public examples.

## Turn each status into a next action

| Status in the response | Next action |
| --- | --- |
| `queued`, `submitting`, `running` | Wait and poll the same task. Start with at least five seconds between requests. |
| `needs_review` | Hold for review. Hold the budget reservation or place it in reconciliation. |
| `succeeded` | Check that outputs are present, fetch them while available, and track settlement separately. |
| `failed` | Record the sanitized failure category and reconcile the ledger before assuming a refund. |

Network timeout, 429 or 503 while reading status are separate from task states. Apply retry/backoff to the status request and keep the existing task ID.

## Try the status handling locally

With Python 3.10 or newer, save this example to `decision.py` and send a JSON task on standard input. The script never makes an HTTP request and never prints a signed output URL.

```python
import json
import sys

PENDING = {"queued", "submitting", "running"}

def decide(task):
    status = task["status"]
    if status in PENDING:
        return {"action": "poll_same_task"}
    if status == "needs_review":
        return {"action": "hold_for_review"}
    if status == "failed":
        return {"action": "reconcile_ledger", "error_code": task.get("error_code")}
    if status == "succeeded":
        action = "fetch_outputs" if task.get("outputs") else "inspect_missing_outputs"
        settlement = task.get("billed_usd")
        return {"action": action, "settlement_usd": settlement}
    return {"action": "inspect_unknown_status"}

if __name__ == "__main__":
    print(json.dumps(decide(json.load(sys.stdin)), sort_keys=True))
```

Example using a synthetic in-progress response:

```sh
printf '%s\n' '{"status":"needs_review","outputs":[],"billed_usd":null}' | python3 decision.py
```

Expected output:

```json
{"action": "hold_for_review"}
```

Treat a null `billed_usd` as unknown, including when a successful job has outputs. The OpenAPI describes that field as a ledger-verified amount when supplied. An unverified estimate or a missing amount belongs in a separate field.

## Inspect the contract before integrating

The current [OpenAPI](https://gikyapi.com/openapi.json) documents task creation, status, cancellation and callback delivery events. The public [model catalog](https://gikyapi.com/api/catalog) gives capability and price metadata. Reading that catalog does not start a job. The example was checked with synthetic states only. No paid task or settlement was tested.

This reference was prepared with AI assistance and checked against the published contract.
