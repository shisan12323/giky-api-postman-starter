# Recover an accepted task in Postman

Run four requests against a loopback mock to see how a client can reconcile an asynchronous task after an uncertain submit. The fixture uses a synthetic model and a demonstration token. It creates no media and has no billing or external services.

## Run the fixture

Use Node.js 18 or later. In this directory, start the fixture on port 8876:

```sh
node server.mjs 8876
```

In Postman, import [the collection](recover-async-task.postman_collection.json), select the collection, and run it in the listed order. The default base URL is `http://127.0.0.1:8876`. You can also use Newman:

```sh
npx --yes newman@6.2.3 run recover-async-task.postman_collection.json --bail
```

The normal run executes four requests and passes twelve assertions. The collection rejects unexpected request URLs before sending anything. Use a local Postman runtime that can reach the fixture. Stop the fixture with Ctrl+C when you're done.

## Follow the task ID

1. **Submit.** The mock accepts the input with HTTP 202. It returns a task ID, an empty output array, and an unknown bill.
2. **Replay.** Send the same bytes and idempotency key again, as you might after losing a response. The mock returns the original task ID.
3. **Change the body.** Keep the key and change the duration. The mock produces a synthetic HTTP 409, which demonstrates why a key must stay tied to its original request.
4. **Reconcile.** Fetch the original task by ID. A synthetic `needs_review` result leaves both the output and settlement unresolved. The client can retain the ID for later inspection.

The mock illustrates a client design. Its status timing and synthetic errors are implementation choices for the exercise. For a real service, use its published contract and poll within its documented limits. The [Giky OpenAPI document](https://gikyapi.com/openapi.json) describes production request fields, task states, and metering. The [public model catalog](https://gikyapi.com/api/catalog) shows current options and published rates. Testing this fixture requires neither service.

See [the task recovery guide](../recover-async-video-job.md) for the same recovery decisions in Python.
