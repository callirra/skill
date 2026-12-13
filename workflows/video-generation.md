# Video Generation Workflow

1. Confirm the video concept, duration and aspect ratio.
2. Run `python3 scripts/callirra_api.py creative` to load cinematic vocabulary and style knowledge.
3. Start from a recipe instead of an empty prompt box:
   ```bash
   python3 scripts/callirra_api.py recipes --category cinematic --limit 40
   python3 scripts/callirra_api.py recipe bridge-pursuit-headlights   # full prompt + settings + credits
   python3 scripts/callirra_api.py scenes                              # curated Seedance scenes
   python3 scripts/callirra_api.py scenes aurora-frozen-lake-night
   ```
   Adapt the prompt to the user's idea; keep the recipe's `config` (model, duration, aspect, resolution) as
   the starting settings. Check the live model options and credit cost before submitting.
4. Choose a video model and operation from `python3 scripts/callirra_api.py models --json`.
   Seedance 2.x generation requires an active Starter or higher subscription. Use the live catalogue for available settings and the credit-cost page for current output and reference-video rates. [Credit costs](https://callirra.com/credit-costs)
   Available IDs are `seedance-2`, `seedance-2-fast`, `seedance-2-mini` `seedance-2.5` and `seedance-2.5-flash`. [Developer guide](https://callirra.com/docs/developer-api#model-operations-and-quotes)
   Use reference material you have the right to use. Prompts and reference inputs are subject to the site's acceptable use policy.
5. Prepare the job as shown in [the example](../examples/seedance-ferry.json), quote it with `videos quote --input examples/seedance-ferry.json` and submit the same file after checking its cost. For a different shot, quote its exact settings first. A flag-based submission looks like this.
   ```bash
   python3 scripts/callirra_api.py generate-video \
     --model seedance-2.5 \
     --prompt "<adapted recipe prompt>" \
     --duration 10 \
     --resolution 720p \
     --wait \
     --out clip.mp4
   ```
6. Wait for terminal status and report the job id plus output URL or error.
7. For a failed request, follow the [error guide](../references/callirra-api-reference.md#request-errors). Check existing tasks before considering another submission. Never automatically repeat a paid request.

Use the operation key and parameters from `GET /v1/models`. Image and video generation have matching quote endpoints at `/v1/images/quote` and `/v1/videos/quote`. Keep the body identical between quote and generation. For catalog image, video and super-resolution operations, the total includes all billable inputs and outputs. Callirra rounds the total once per job to the nearest whole credit, with a minimum of 1 credit. MiniMax H3 offers `t2v`, `f2v`, `r2v` and `v2v`. The `video-super-resolution` tool takes operation `vsr`, one uploaded video in `parameters.input_video` and no prompt.

```bash
python3 scripts/callirra_api.py videos quote --input video.json
python3 scripts/callirra_api.py generate-video --input video.json --wait --out clip.mp4
```

### Media tools

Use `GET /v1/models` for current options. Check `limits.durationByResolution` before choosing a video duration. For a model in category `tool`, use the endpoint for `toolMedia` and omit the prompt. Set `operation` to the model ID except for `video-super-resolution`, which uses `vsr`. Image tools `image-remove-bg`, `image-enhance` and `image-upscale` take one item in `parameters.image_urls`. Upscaling accepts `upscaling_resize` of 2 or 4. Video tools `video-enhance`, `video-unblur`, `video-remove-bg` and `video-remove-bg-replace` take one owned video in `parameters.input_video`. For replacement, provide one background in `image_urls` or an RGB string such as `"40,150,192"` in `bg_color`. Preserve the WebM container for transparent video. Send the same parameters to the quote and generation endpoints.
