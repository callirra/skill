# Image Generation Workflow

For Flare (`gpt-image-2-6`) and Sunburst (`gpt-image-2-6-sunburst`), quote and submit `i2i` with one to sixteen ordered references in `parameters.image_urls` or `image_asset_ids`. Send only one list. Describe the role of each reference without changing the order.

Read the selected version's character limit from `params.version.maxPromptByValue`. Midjourney 8.1 and 8.2 allow 1,024 characters. If the prompt exceeds the limit, ask the user for an approved revision. One Midjourney request returns four images. Use `--json` to keep every entry in `data`. `--out` selects the first image.

Check the selected model and operation before preparing the image request. Use the [prompt examples](curated-prompts.md) to describe the subject, framing and lighting.

1. Ask the user for the visual goal or prompt.
2. Run `python3 scripts/callirra_api.py creative` to load curated style and resource knowledge.
3. Start with [a Nano Banana 3 brief](https://github.com/callirra/nano-banana-3-prompt-atlas) or a prompt in [Image Prompts Studio](https://callirra.com/image-prompts-studio).
4. Run `python3 scripts/callirra_api.py models` and choose a suitable image model.
5. If a reference image is needed, run `python3 scripts/callirra_api.py upload --file ./frame.png`.
6. Quote the full body with `images quote --input image.json`. If `uses_daily_free_image` is true, add `--expected-free-image` when submitting the same settings. This protects the free quote when other jobs are in flight. For an approved paid job, omit the flag. The example below permits a free task only.
   ```bash
   python3 scripts/callirra_api.py generate-image \
     --model nano-banana-3 \
     --prompt "<template prompt adapted to the user idea>" \
     --operation t2i \
     --expected-free-image \
     --request-id my-image-001 \
     --out ./output.png
   ```
7. Return the output path or URL and ask whether the user wants revisions.

For a complete image request, use `generate-image --input image.json --out output.png`. The JSON can include quality, aspect ratio, raster output format, scene, reference arrays and validated studio metadata. Flags override the corresponding values. Check the selected operation in the catalog before submitting.

Preserve the image `--request-id` caller key and complete settings. After a timeout, check existing tasks, assets and usage first. Never automatically repeat a paid submission. For an authorized replay, use identical settings and the same key. If the request was accepted, the server returns `409 image_request_exists` and the durable `request_id` without generating again. A job row also supplies `job_id` and `status_url`. Read the returned `status_url` using an authenticated GET, or `images get --id <job_id>`. Otherwise write `{"request_id":"<durable_request_id>"}` to a filter file and run `images list --query filters.json`. Older ledger-only requests may have no job row. The caller key becomes an owner-scoped durable ID, so list filters use the returned durable ID. Reads return job status and asset count. Use `assets list/get` for completed output URLs. Changed settings require a new, separately authorized generation. See the [error guide](../references/callirra-api-reference.md#request-errors) for concurrency and rate limits.

The quote covers the complete job, including any billable reference images. A paid image task costs at least 1 credit and rounds once to the nearest whole credit. A daily allowance task uses zero credits. A multi-image result still uses one daily task. On `409 daily_free_images_changed`, refresh the quote and obtain approval for any paid alternative. Supply returned upload URLs or an ordered `image_asset_ids` array for image edits.

### Media tools

Use `GET /v1/models` for current options. Check `limits.durationByResolution` before choosing a video duration. For a model in category `tool`, use the endpoint for `toolMedia` and omit the prompt. Set `operation` to the model ID except for `video-super-resolution`, which uses `vsr`. Image tools `image-remove-bg`, `image-enhance` and `image-upscale` take one item in `parameters.image_urls`. Upscaling accepts `upscaling_resize` of 2 or 4. Video tools `video-enhance`, `video-unblur`, `video-remove-bg` and `video-remove-bg-replace` take one owned video in `parameters.input_video`. For replacement, provide one background in `image_urls` or an RGB string such as `"40,150,192"` in `bg_color`. Preserve the WebM container for transparent video. Send the same parameters to the quote and generation endpoints.
