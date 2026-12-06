# Run with hurl --test giky-hurl-contract-smoke.hurl
# Both requests read public metadata.
GET https://gikyapi.com/openapi.json
HTTP 200
[Asserts]
jsonpath "$.openapi" startsWith "3.1."
jsonpath "$.paths['/api/catalog'].get.security" count == 0
jsonpath "$.paths['/v1/tasks'].post.parameters[?(@.name == 'Idempotency-Key')].required" == true
jsonpath "$.paths['/v1/tasks'].post.responses['202']" exists
jsonpath "$.components.schemas.Task.properties.status.enum[?(@ == 'needs_review')]" == "needs_review"

GET https://gikyapi.com/api/catalog
HTTP 200
[Asserts]
jsonpath "$.currency" == "USD"
jsonpath "$.models[?(@.slug == 'wan-3-0')].prices[?(@.operation == 'image-to-video' && @.resolution == '720p' && @.duration == 5)].unit" == "second"
jsonpath "$.models[?(@.slug == 'wan-3-0')].prices[?(@.operation == 'image-to-video' && @.resolution == '720p' && @.duration == 5)].amount" matches "^[0-9]+([.][0-9]+)?$"
