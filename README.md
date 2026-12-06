# Giky API Model Catalog Quickstart

Search the public Giky API catalog and estimate the published price of a short AI video before starting a task. The collection contains two read-only requests. You can run both together without an API key or generation credits.

## Use the collection

1. In Postman, choose **Import** and open [giky-api-catalog.postman_collection.json](giky-api-catalog.postman_collection.json).
2. Open **Look up a quoted video price** and choose **Send**. In the response, expand the selected model for its supported operations and inputs.
3. Open the Postman Console to see the matched rate and estimated total. The default is a five-second Wan 3.0 image-to-video job at 720p.
4. To compare another model, change the collection variables and send the same request again. Match the model slug, operation, resolution, and duration exactly.
5. Use **Inspect the published OpenAPI document** to confirm authentication and the required headers before building a separate integration.

The estimate uses the catalog row for the exact duration and resolution. The sample matches only a standard row without conditions. For conditional pricing, inspect that model’s price entries before choosing a configuration.

## Run from a terminal

With Node.js installed, run the same two public requests through Newman:

    npx --yes newman@6.2.3 run giky-api-catalog.postman_collection.json --bail

## Use cURL instead

    curl -fsS https://gikyapi.com/api/catalog | jq '
      .models[]
      | select(.slug == "wan-3-0")
      | .prices[]
      | select(.operation == "image-to-video" and .resolution == "720p"
          and .duration == 5 and .unit == "second" and .when == {})
      | {amount, unit, duration, operation, resolution}
    '

The public catalog describes pricing and model capabilities. Generation is a separate authenticated operation with prepaid USD usage. For that integration, refer to the [Giky API documentation](https://gikyapi.com/docs/) and [OpenAPI document](https://gikyapi.com/openapi.json).

## Inspect the OpenAPI with Kiota

With the [Kiota CLI](https://learn.microsoft.com/en-us/openapi/kiota/install) installed, inspect the
live operation tree from the publisher's OpenAPI document:

    kiota show -d https://gikyapi.com/openapi.json

The [GitHub index entry](apis.json) also points Kiota search to that document. Running `kiota show`
reads the OpenAPI document without calling a generation endpoint.

## 在 Postman 里查模型报价

导入集合后，运行 **Look up a quoted video price**。打开 Postman Console 可看到匹配的每秒报价和按时长计算的估算。修改集合变量可以对比不同模型、操作、分辨率和时长。目录查询无需密钥，视频生成另按用量付费。
