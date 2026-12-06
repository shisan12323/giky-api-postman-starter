# Contract testing an asynchronous REST task with Pact Python

This short workshop checks how a client resumes an existing paid task after a provisional state or a rate limit. It uses a synthetic media-task provider modelled on the [Giky API REST contract](https://gikyapi.com/openapi.json). The two HTTP servers bind only to loopback. The workshop uses sample data and creates no live tasks or media.

## Prerequisites

Python 3.11 or later and the Pact Python wheel. You can complete the workshop locally without a vendor account, API key, Docker or a Pact Broker. Package installation needs internet access. Run these commands from the workshop directory.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
export PACT_DO_NOT_TRACK=true
python workshop.py --contract-dir ./pacts
```

## 1. Write the contract from the consumer's point of view

Read `TaskConsumer` and `run_consumer` in `workshop.py`. The client sends a single request with a fixed synthetic `Idempotency-Key`, saves the UUID in the HTTP 202 response, and uses that UUID for subsequent reads. The Pact mock expects the client to make these three interactions.

| Interaction | What the consumer needs |
| --- | --- |
| `POST /v1/tasks` | HTTP 202 and a task UUID. The request includes the same idempotency key used by the client. |
| `GET /v1/tasks/{id}` while under review | HTTP 200 and `needs_review`. The client retains the existing UUID. |
| `GET /v1/tasks/{id}` while rate limited | HTTP 429 with `Retry-After: 5`. The next action schedules another read of the same UUID. |

Open the Pact V4 JSON under `pacts/` to see the request, response, and headers for each interaction. The existing-task lookup URL carries the identifier. The consumer's scheduling decision retains that identifier and does not create a fresh task.

## 2. Replay the contract against the provider fixture

After the consumer passes, the verifier reads the saved pact and sends each request to a separately running HTTP fixture. It checks the status, the response JSON and the header the consumer needs. The successful run ends with `Three Pact V4 interactions verified against the loopback fixture.`

## 3. Break a provider response and observe the failure

```sh
python workshop.py --break-retry-header
```

The consumer contract still generates successfully. The provider fixture omits the `Retry-After` header and the verifier reports a mismatch for the rate-limited read. Remove the flag and run again to restore a passing verification.

## Using the pattern with a real service

Keep the request key and task UUID available to the background worker. Follow the service's documented polling interval and retry rules. Treat `needs_review` as provisional. A real Giky generation request requires separate Bearer credentials and prepaid usage. The workshop ends before any live call. [REST documentation](https://gikyapi.com/docs/) · [Billing](https://gikyapi.com/docs/billing/) · [Pact provider verification](https://docs.pact.io/provider).
