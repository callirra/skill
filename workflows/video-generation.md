# Video Generation Workflow

Count prompt characters as Unicode code points. Check the operation's limit again after expanding asset mentions. Use `f2v` for ordered start/end frames and `r2v` for visual references when listed. Seedance 2.5 derives its frame canvas from the images, so omit `parameters.aspect_ratio` for its `f2v` operation.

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
   All active image and video models accept free credits. Free accounts receive up to 18 credits on signup day and 15 per day after that. Unused free credits expire at 00:00 UTC each day. Review the quote for your selected settings. Check your live catalog and [current rates](https://callirra.com/credit-costs).
   The Seedance IDs are `seedance-2`, `seedance-2-fast`, `seedance-2-mini`, `seedance-2.5` and `seedance-2.5-flash`. [Developer guide](https://callirra.com/docs/developer-api)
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

Use the operation key and parameters from `GET /v1/models`. The quote includes all billable inputs and outputs. Callirra rounds the total once per job to the nearest whole credit, with a minimum of 1 credit for paid tasks. MiniMax H3 offers `t2v`, `f2v`, `r2v` and `v2v`. For H3 at 480P, text, frame and reference-image requests support 4–15 seconds in one-second steps. A video reference requires 768P or 2K. For Lumen 2.3 Fast, use 768p or 1080p.

### Compare the same five-second camera move

The three examples below use a single red cable car and a locked camera at 1080p. Check continuity where the car passes behind the tower. Kling 4.5 Preview has no audio toggle in this operation. The other two examples use their native audio settings.

```bash
python3 scripts/callirra_api.py videos quote --input examples/kling-cable-car.json
python3 scripts/callirra_api.py videos quote --input examples/pixverse-cable-car.json
python3 scripts/callirra_api.py videos quote --input examples/magi-cable-car.json
```

The bundled rate snapshot gives 50, 28 and 20 credits respectively. A quote creates no render. After the user chooses, save the approved body as `video.json` and confirm its live quote before the second command below.

```bash
python3 scripts/callirra_api.py videos quote --input video.json
python3 scripts/callirra_api.py generate-video --input video.json --wait --out clip.mp4
```

### Media tools

The `video-super-resolution` tool takes operation `vsr`, one uploaded video in `parameters.input_video` and no prompt.

Use `GET /v1/models` for current options. Check `limits.durationByResolution` before choosing a video duration. For a model in category `tool`, use the endpoint for `toolMedia` and omit the prompt. Set `operation` to the model ID except for `video-super-resolution`, which uses `vsr`. Image tools `image-remove-bg`, `image-enhance` and `image-upscale` take one item in `parameters.image_urls`. Upscaling accepts `upscaling_resize` of 2 or 4. Video tools `video-enhance`, `video-unblur`, `video-remove-bg` and `video-remove-bg-replace` take one owned video in `parameters.input_video`. For replacement, provide one background in `image_urls` or an RGB string such as `"40,150,192"` in `bg_color`. Preserve the WebM container for transparent video. Send the same parameters to the quote and generation endpoints.
