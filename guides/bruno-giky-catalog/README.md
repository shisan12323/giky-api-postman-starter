# Giky API Catalog for Bruno

Inspect current model input schemas, price units and price revisions before
adding a model to a video pipeline. This OpenCollection contains two GET
requests and needs no API key, account or payment to run.

Open this directory as a collection in Bruno, or clone the repository and run
`bru run` from `guides/bruno-giky-catalog`. The collection was exercised with
Bruno CLI 4.4.0. The requests go directly to `gikyapi.com`.

1. **Read model catalog** loads `/api/catalog` and checks the model slugs, USD
   currency and the price unit of a 720p, five-second Wan 3.0 example. The
   assertion reads the price at runtime and tolerates price revision changes.
2. **Read OpenAPI definition** loads `/openapi.json` and checks the split
   between the keyless catalog and the authenticated, idempotent task protocol.

A synthetic comparison row for explaining the shape is
`{"operation":"text-to-video","resolution":"720p","duration":5,"unit":"second","amount":"0.150000"}`.
This made-up rate illustrates the shape. Multiply the current amount by the
requested output seconds for an estimate and keep the catalog revision with
that estimate. A task's settled `billed_usd` may differ or be unavailable.

Running the collection uses the public read-only endpoints. The separate
video-generation API requires a server-side Bearer key and charges for usage.
Its create operation requires a stable `Idempotency-Key`. The authenticated task
lookup should be polled at least five seconds apart. A network error or
`needs_review` leaves the job unresolved.

[Public catalog](https://gikyapi.com/api/catalog) ·
[Official OpenAPI](https://gikyapi.com/openapi.json) ·
[Giky API docs](https://gikyapi.com/docs/)
