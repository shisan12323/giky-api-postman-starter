# Check Giky API's public contract with Hurl

Use this smoke test before updating an asynchronous video integration. It checks that the public OpenAPI contract still documents required task idempotency and an unresolved review state. It also checks that the model catalog still exposes a USD per-second price for the selected input and format.

## Run the test

Install [Hurl](https://hurl.dev/docs/installation.html). With Hurl on your path, run this command in the guide directory.

```sh
hurl --test --connect-timeout 10 --max-time 20 giky-hurl-contract-smoke.hurl
```

Hurl 8.1.0 passed both public requests on December 6, 2026. The test uses two HTTPS GETs, needs no API key, submits no generation, and stores no media.

| Public resource | Contract checked |
| --- | --- |
| [OpenAPI document](https://gikyapi.com/openapi.json) | OpenAPI 3.1, empty security requirement for catalog reads, required Idempotency-Key for task submission, documented HTTP 202, and the `needs_review` task state |
| [Model catalog](https://gikyapi.com/api/catalog) | USD currency, a 720p five-second image-to-video row for `wan-3-0`, a per-second unit and a decimal price string |

The price assertion checks the unit and format so a rate revision alone does not fail the smoke test. The endpoint or catalog can still make a genuine breaking change, which is why the operation, resolution and duration are matched explicitly.

The [API reference](https://gikyapi.com/docs/) describes authentication and generation charges. The smoke test checks the published contract. End-to-end generation, job recovery, and billing settlement require their own tests.
