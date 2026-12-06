# Recover a Giky task from a saved ID with Arazzo

This example uses Arazzo 1.0.1 and a local synthetic API to demonstrate how a job can finish after the process that created it exits. The first CLI run captures the accepted task ID and writes it to a temporary file. A second CLI run reads that file and resumes the same task. The fixture returns `needs_review` once, then `succeeded`.

## Run the example

Use Node.js 22.15 or later on the 22.x line, or Node.js 24 and later. From this directory:

```sh
npm ci --ignore-scripts
npm run verify
```

The verifier binds to an ephemeral loopback port and invokes the pinned UseArazzo runner twice. It asserts one POST and two GETs to the same task ID. The fixture never calls Giky, downloads the sample URL, or uses generation credits. The task ID, prompt, and result URL are synthetic.

The one-second retry in this example is for the local fixture. When integrating the live Giky API, follow the [current API documentation](https://gikyapi.com/docs/) and [OpenAPI contract](https://gikyapi.com/openapi.json). A real generation request uses a server-side API key and prepaid funds. Keep the idempotency key stable for the same submission, persist the accepted task ID, and use the documented polling interval. A review state can stay unresolved, so keep reads bounded and preserve the task ID for a later check.
