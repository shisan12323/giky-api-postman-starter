# Resume a job progress feed with Server-Sent Events

A job ID identifies the request that created the work. An event cursor identifies the last progress message a client received. Keeping both lets a frontend reconnect without creating another job.

This sample uses Python 3.13, SQLite and synthetic events on loopback. The fixture models one job. It uses no account, secret, media generation or external API call.

## Run the fixture

```sh
fixture_dir="$(mktemp -d)"
python3 check.py "$fixture_dir/job.sqlite"
```

The test starts a local HTTP server, records three example updates and reconnects after stopping and starting the listener with the same database. Event IDs 2 and 3 are replayed after the client sends `Last-Event-ID: 1`. If history has been pruned, the service sends a named `snapshot` event with the latest state. An ordinary `GET /snapshot` remains available to clients that cannot keep an event feed open.

SQLite stores the state change, event cursor and deduplication key in one transaction. A repeated fixture key returns its prior sequence and leaves the current state unchanged. This demonstration retains deduplication keys even after replay records are pruned. In a production application, scope keys and cursors to the authenticated job and keep deduplication records at least as long as your upstream retry window.

The HTTP fixture returns a finite event batch so the checks can run without a browser. A continuous server uses the same event framing, keeps the response open while needed and closes or stops reconnecting after terminal status. Apply authentication, a bounded buffer, heartbeat timing and deployment-specific response flushing to your own implementation.

## Adapting to a media API

Persist the ID returned by your provider and keep the provider credential on the application server. Use a provider status endpoint or a verified completion event to update your own store. Feed that store to the browser. If you use Giky API, the provider status operation is `GET /v1/tasks/{id}`. The `/events` in this sample is the application's event feed. Giky API documents `GET /v1/tasks/{id}/events` as callback-delivery diagnostics.

- [Server-Sent Events specification](https://html.spec.whatwg.org/multipage/server-sent-events.html)
- [Giky API developer documentation](https://gikyapi.com/docs/)
- [Giky API OpenAPI contract](https://gikyapi.com/openapi.json)
