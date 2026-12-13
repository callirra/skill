# Callirra Python helper and public API reference

The default API base is `https://api.callirra.com`. Send `Authorization: Bearer sk-cal-…` with each request. Run `capabilities` to check which endpoints the server offers.

## Authentication and units

Set `CALLIRRA_API_KEY`, or run `setup-api-key` to save a key in `~/.config/callirra/api_key`. `CALLIRRA_API_BASE` selects a development or deployed server. The helper identifies itself with a Callirra User-Agent.

| Surface | Credit units on the wire | Helper output |
| --- | --- | --- |
| `/v1/balance` fields `credits` and `available`, `/v1/usage` field `cost_credits`, video `credits_reserved` | Hundredths of a credit, e.g. `"5400"` is 54 credits | The helper already displays credits |
| Image result `credits_consumed` and optional job field `creditsConsumed` | Credits | Use the returned number directly |
| `/v1/polish/*`, `/v1/constellation/*` | Public/display credits; fractional values are meaningful | JSON remains unchanged |
| `/v1/images/quote`, `/v1/videos/quote` | Public `credits` for one job | Use the quoted total directly |
| Offline recipe snapshots | Historical public credits | Starting reference; refresh the quote |

Use `available` to check your generation balance. Active subscriptions unlock Constellation. Prompt polishing has a separate daily allowance.

## Choose a model and operation

Run `models` for a short list of IDs and `models --json` for the full `GET /v1/models` response. Its `data` array reflects current availability and access for the API key.

1. Pick the model `id` and check `category`. For a tool, use `toolMedia` to choose the image or video endpoint.
2. Select a `key` from `operations` and pass it as `operation`. The model's `primary` is the default key.
3. Build `parameters` using `params`. Check `promptRequired`, `minPrompt`, `maxPrompt`, reference counts in `inputBounds` and any conditional `limits`.
4. Run `images quote --input image.json` or `videos quote --input video.json` with the exact generation body. Use `credits` as the total and refresh the quote after any change.

## Command shape

```bash
python3 scripts/callirra_api.py <namespace> <action> \
  --id <resource-id> --input request.json --query filters.json
```

Only actions requiring a resource take `--id`. Write exact endpoint fields in a UTF-8 JSON **object** file. GET filters use `--query`, or `--take`, `--cursor`, `--before`. Mutating actions receive only the input object. Task actions may use `--wait --timeout-seconds 900 --interval-seconds 3`. The helper returns raw modern JSON, preserving field names and credit units.

Paid actions accept a stable request ID from the input file or `--request-id`. If absent, the helper creates one and prints it to stderr **before** sending. Preserve it for recovery. The helper never retries a POST automatically. HTTP/transport errors redact API keys. Failed waits exit 1. Uncertain submission, pending settlement, blocked or partial work exit 2. Completed waits exit 0.

## Resume and reuse media

- `models --offline --category tool --json` lists the bundled media tools. Omit `--offline` for an account-specific lookup. Add `--model seedance-2.5 --operation v2v` to a video lookup for its exact reference fields.
- `generate-image --json` includes the image result and, when supplied, its durable request ID. Use `--out` separately for a file.
- `videos list --take 10` returns recent tasks. `task JOB_ID --wait --timeout-seconds 600 --out final.mp4` resumes a task without spending again. Match the filename extension to the chosen format. `cancel JOB_ID` requests cancellation.
- `storyboard JOB_1 JOB_2` combines 2–6 distinct completed video jobs from your account. Inspect the resulting MP4 for sequence and completeness. For exact ordering, use a Constellation video-join graph.
- `upload --file poster.png --model nano-banana-3` checks the intended model's image limits. `refresh-references ID_1 ID_2` takes up to 50 storage IDs from uploads. Use their returned URLs for URL fields and asset IDs for asset fields.
- `--no-generate-audio`, `--no-camera-fixed` and `--no-return-last-frame` override corresponding top-level controls. Use only controls supported by the selected operation. Avoid mixing top-level overrides with a conflicting `parameters` object.
- `generated` with `receipt_pending` or `awaiting_payment` reports pending settlement. Use `polish pending` or `polish run --id RUN_ID` to follow up without resubmission.

## Request errors

The helper prints the HTTP status, a local message and public `error.code` when available. Keep the returned `request_id` for support. A failed image job uses `errorCode` and a failed video job uses `error_code`. Never automatically repeat a paid submission.

| Code | Next step |
| --- | --- |
| `invalid_request_error`, `reference_media_rejected` | Check settings and media against the operation. |
| `prompt_rejected`, `content_policy` | Review the prompt or references before another attempt. |
| `invalid_api_key`, `model_gated`, `model_not_found` | Check the key, access and current model list. |
| `insufficient_quota` | Compare `balance` with a fresh quote. |
| `concurrency_limit` | Wait for running jobs to finish before submitting again. `Retry-After` may be absent. |
| `rate_limit_exceeded` | Slow down requests. Honor `retry_after` when provided. |
| `media_capacity_exceeded` | Generation is temporarily busy. Check again later. |
| `moderation_unavailable` | The content check could not finish. Check existing tasks and try again later. |
| `billing_sync_unavailable` | Your credit balance could not be verified. Check existing tasks and your balance before trying again later. |
| `upstream_error`, `assistant.unavailable`, `internal_error` | Check for an existing task before trying again. |

For `429 concurrency_limit`, optional integers `active` and `limit` show occupied generation slots and your account limit. A batch can include `required` for the number of slots it needs. If `required` exceeds `limit`, reduce the number of shots. Otherwise wait until enough jobs finish.

## Media prompt polish

Fetch `GET /v1/polish/catalog` to choose a model and `GET /v1/polish/allowance` for the available allowance. The quote uses `POST /v1/polish/price`. Submit `POST /v1/polish` with the same media context and a stable requestId. Read `GET /v1/polish/runs/{id}` for the editable prompt.

```bash
python3 scripts/callirra_api.py polish catalog
python3 scripts/callirra_api.py polish quote --input draft.json
python3 scripts/callirra_api.py polish create --input request.json --request-id polish_example_001 --wait
```

## Image request recovery

`generate-image --request-id <caller-key>` sends an `Idempotency-Key` header (1–128 visible ASCII characters without spaces). Preserve the key and exact settings after an uncertain response. If the first request was accepted, identical replay returns `409 image_request_exists` with the original `request_id`. A changed body with the same key returns `image_idempotency_conflict`.

`images list` reads GET `/v1/images/jobs` and returns `{jobs,total}`. Filter JSON supports `take` (1–100), `skip`, `status`, `model` and `request_id`. This filter takes the owner-scoped durable request ID from the response/error, rather than the original caller key. `images get --id <job_id>` reads GET `/v1/images/jobs/:id` and returns `{job}`; use the job's `id`. Replay `409 image_request_exists` returns the durable `request_id` and includes `job_id`/`status_url` only when a job row exists. Prefer authenticated GET of the returned `status_url`; otherwise list by durable `request_id`. Older ledger-only requests may have no job row; preserve the original key and inspect owned assets/usage before separately authorizing new generation. Job views include status, image and asset counts, prompt and error categories. Some completed jobs also include `creditsConsumed`. Read assets and usage for delivered output URLs and charges.

## Assets and collections

`upload --file reference.png --collection <id>` uses multipart `/v1/media/references/upload`; it returns `assetId` for library references and `id` for storage. Supported original upload limits: image 20 MiB, audio 15 MiB, video 100 MiB. Owner and format validation still apply.

| Namespace/action | Endpoint |
| --- | --- |
| `assets list` / `get` | GET `/v1/assets` / `/v1/assets/:id` |
| `assets create` / `update` | POST `/v1/assets` / PATCH `/v1/assets/:id` |
| `assets organize` | POST `/v1/assets/organize` with `{ids,favorite?,collection_id?}` |
| `assets delete` / `delete-many` | DELETE `/v1/assets/:id` / POST `/v1/assets/delete` with `{ids}` |
| `collections list` / `create` | GET / POST `/v1/asset-collections`; creation `{name}` |
| `collections update` / `delete` | PATCH / DELETE `/v1/asset-collections/:id`; update `{name}` |

Asset list filters include `take,cursor,q,mediaType,source,favorite,collection_id,sort,space,since_days`. Update accepts `{title?,favorite?,collection_id?}`. An asset belongs to at most one collection; favorites are independent. Removing a collection detaches its assets while preserving files. Deleting/hiding assets is a separate operation.

## Constellation and media tools

Prefix: `/v1/constellation`; helper namespace: `workflow`.

| Action | Method and suffix | Input |
| --- | --- | --- |
| `catalog` | GET `/catalog` | Real node/model settings and starter graphs |
| `projects` / `create` | GET / POST `/projects` | POST `{name,graph,requestId?}` |
| `project` / `update` / `delete` | GET / PATCH / DELETE `/projects/:id` | PATCH `{name,graph,revision}` |
| `quote` | POST `/quote` | `{graph}` → validation, `credits`, `graphHash`, estimated flags |
| `run` / `runs` | POST / GET `/projects/:id/runs` | POST `{requestId,graphHash,maximumCredits,targetNodeId?}` |
| `status` / `cancel` | GET `/runs/:id` / POST `/runs/:id/cancel` | Current run / stop future steps |
| `plan` | POST `/projects/:id/plan` | `{instruction,modelId,requestId,locale?}` → `{runId,status,...}` |
| `plan-status` | GET `/plans/:id` | Direct plan record with editable graph |
| `tools` | POST `/tools` | `{requestId,kind,config,inputs}` → `{run}` |

A graph is `{version:1,nodes:[{id,kind,position:{x,y},config}],edges:[{id,source,sourcePort,target,targetPort}],viewport?}`. Discover valid ports, defaults and settings from the catalog. Store owned asset IDs, not preview URLs. Use the saved project graph and its matching quote hash for a run. Generated dependent text may make later costs estimated; the accepted maximum controls each new paid submission.

Tool kinds: `image-resize`, `video-trim`, `video-resize`, `video-frame`, `audio-extract`, `audio-trim`, `audio-pad`, `audio-mix`, `video-join`. Input port names and config come from the catalog; inputs map those ports to owned asset IDs. These deterministic tools currently use no generation credits. Check plan charges separately from media generation. Stop at blocked/partial states and preserve completed output; a retry is not an instruction to repeat already purchased steps.

## Existing media commands

Use the quoted `credits` total for the job, including billable references. MiniMax H3 offers `t2v`, `f2v`, `r2v` and `v2v`. The `video-super-resolution` tool takes operation `vsr`, one uploaded video in `parameters.input_video` and no prompt.

`models`, `balance`, `usage`, `generate-image`, `generate-video`, `task`, `cancel` and `upload` retain their existing command forms. Images return `data[].url` or base64 content. Video uses `/v1/videos`, GET status and key-authenticated `/v1/videos/:id/content`. Signed output URLs expire; retained owned asset access can produce a fresh view. Retention applies to downloads as well as library lists.

Offline commands `recipes`, `recipe`, `scenes`, `creative` read bundled JSON and require no API key. Historical recipe counts and quotes are reported from their snapshots rather than treated as a live model catalog.

### Media tools

Use `GET /v1/models` for current options. Check `limits.durationByResolution` before choosing a video duration. For a model in category `tool`, use the endpoint for `toolMedia` and omit the prompt. Set `operation` to the model ID except for `video-super-resolution`, which uses `vsr`. Image tools `image-remove-bg`, `image-enhance` and `image-upscale` take one item in `parameters.image_urls`. Upscaling accepts `upscaling_resize` of 2 or 4. Video tools `video-enhance`, `video-unblur`, `video-remove-bg` and `video-remove-bg-replace` take one owned video in `parameters.input_video`. For replacement, provide one background in `image_urls` or an RGB string such as `"40,150,192"` in `bg_color`. Preserve the WebM container for transparent video. Send the same parameters to the quote and generation endpoints.
