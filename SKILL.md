---
name: callirra-media-generator-skill
description: Use Callirra to quote and create images or videos with Nano Banana 3, Seedance 2.x, Kling 4.5 Preview, PixVerse V7, MAGI-2 and other models. Manage private assets and collections, run media tools and build Constellation workflows. Includes a Python helper and offline prompt recipes.
---

# Callirra Creative Platform Skill

Use the bundled zero-dependency Python helper for Callirra tasks. Run commands from this skill directory, or resolve `scripts/callirra_api.py` against it. `CALLIRRA_API_KEY` supplies a `sk-cal-…` key; `CALLIRRA_API_BASE` selects the server and defaults to `https://api.callirra.com`.

```bash
python3 scripts/callirra_api.py --help
python3 scripts/callirra_api.py capabilities
```

## Choose the relevant workflow

Inspect the selected operation in the live catalog. Check `params.version.maxPromptByValue` before using the general `maxPrompt` bound. Midjourney versions 8.1 and 8.2 allow 1,024 characters. Keep all four results from one request. For GPT Image 2.6 edits, keep 1–16 images in order in a single `i2i` request.

| Task | Read |
| --- | --- |
| Offline model IDs and modes | [references/models.md](references/models.md) |
| A poster and a short film from one brief | [workflows/poster-to-motion.md](workflows/poster-to-motion.md) |
| Image generation, references and timeout recovery | [workflows/image-generation.md](workflows/image-generation.md) |
| Video creation, polling and downloads | [workflows/video-generation.md](workflows/video-generation.md) |
| A web article or campaign with a consistent visual style | [workflows/ai-seo-visual-pipeline.md](workflows/ai-seo-visual-pipeline.md) |
| Assets, collections, Constellation and tools | [workflows/constellation.md](workflows/constellation.md) |
| Request fields, credit units and recovery | [references/callirra-api-reference.md](references/callirra-api-reference.md) |
| Prompt starting points | [workflows/curated-prompts.md](workflows/curated-prompts.md) |

## Discover before submitting

Use `capabilities` to check the available endpoints. Run `models --json` for the account's current `GET /v1/models` response. Select an `id` and an operation `key`, check `params`, `inputBounds` and `limits`, then quote the exact request with `images quote` or `videos quote`. Use the quote's `credits` as the job price.

All active image and video models accept free credits. Free accounts receive up to 18 credits on signup day and 15 per day after that. Unused free credits expire at 00:00 UTC each day. Review the quote for your selected settings. The separate Constellation API requires an active Starter or higher subscription.

Image quotes include `uses_daily_free_image` and `daily_free_images.remaining`. A quote does not reserve a free task. For an approved free image, add `--expected-free-image` to `generate-image` or put `"expected_free_image": true` at the top level of the request. On `409 daily_free_images_changed`, stop and quote again. Only proceed with a paid request if the user approves the cost. Videos and standalone tools use their own rates.

## Preserve the user's intent and budget

Use the requested creative direction, owned references and approved spending. Quote image, video, enhancement and workflow requests before submitting. Preserve the settings and expected charges. A Constellation plan is an editable draft. A request for a plan does not itself authorize media generation.

Paid submissions are sent once. Preserve the helper's printed `requestId` or `request_id` and the returned task/run ID. After a timeout or uncertain response, query the same task or recover it by its stable ID before considering a new submission. `--wait` performs bounded GET polling; an elapsed wait leaves the original task running. `generated` with `receipt_pending` means the answer exists and billing is pending. `awaiting_payment`, `blocked` or `partial` requires the indicated action and is reported distinctly from completed work.

Never automatically repeat a paid submission. For `429 concurrency_limit`, wait until enough active jobs finish. Reduce the batch if `required` exceeds `limit`. A retry time may be absent. For `429 rate_limit_exceeded`, slow down requests and respect `retry_after` if available. `moderation_unavailable` means the content check could not finish. `billing_sync_unavailable` means the credit balance could not be verified. Check existing tasks before trying again later.

Report the actual terminal state, credit charge when settled, and delivered file or usable output URL. Assets remain owner-scoped; use upload `assetId` for references and workflow inputs. Download signed outputs while accessible, or request a fresh owned asset view. Keep keys in environment/configuration and redact them from errors and shared output.

## Offline resources

`recipes`, `recipe <slug>`, `scenes` and `creative` read the bundled snapshots without a key or network. Their saved settings and prices are starting references; a current catalog/quote determines submission settings and cost. Image Prompts Studio provides additional image templates on the website. Use `models --offline --model nano-banana-3` for offline drafting. Never treat offline access as evidence of plan entitlement.
