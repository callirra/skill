---
name: callirra-media-generator-skill
description: Use Callirra to create or edit images with Nano Banana 3, generate or edit videos with Seedance 2.x and other models, run media tools, polish media prompts, manage private assets and collections, and build or run Constellation workflows from an API key. Includes a Python helper and offline prompt recipes.
---

# Callirra Creative Platform Skill

Use the bundled zero-dependency Python helper for Callirra tasks. Run commands from this skill directory, or resolve `scripts/callirra_api.py` against it. `CALLIRRA_API_KEY` supplies a `sk-cal-…` key; `CALLIRRA_API_BASE` selects the server and defaults to `https://api.callirra.com`.

```bash
python3 scripts/callirra_api.py --help
python3 scripts/callirra_api.py capabilities
```

## Choose the relevant workflow

| Task | Read |
| --- | --- |
| Offline model IDs and modes | [references/models.md](references/models.md) |
| A poster and a short film from one brief | [workflows/poster-to-motion.md](workflows/poster-to-motion.md) |
| Image generation, references and timeout recovery | [workflows/image-generation.md](workflows/image-generation.md) |
| Video creation, polling and downloads | [workflows/video-generation.md](workflows/video-generation.md) |
| Media prompt polishing | [workflows/prompt-polish.md](workflows/prompt-polish.md) |
| Assets, collections, Constellation and tools | [workflows/constellation.md](workflows/constellation.md) |
| Request fields, credit units and recovery | [references/callirra-api-reference.md](references/callirra-api-reference.md) |
| Prompt starting points | [workflows/curated-prompts.md](workflows/curated-prompts.md) |

## Discover before submitting

Use `capabilities` to check the available endpoints. Run `models --json` for the account's current `GET /v1/models` response. Select an `id` and an operation `key`, check `params`, `inputBounds` and `limits`, then quote the exact request with `images quote` or `videos quote`. Use the quote's `credits` as the job price.

New Constellation operations require an active paid subscription. Polish can use ordinary credits and the subscriber's daily allowance. The helper displays balances, usage and video reservations in credits.

## Preserve the user's intent and budget

Use the requested creative direction, owned references and approved spending. Quote image, video, enhancement, fixed-price polish and workflows before submitting; preserve accepted settings and expected charges. AI plans and polished prompts are editable drafts. Apply them only as needed for the requested outcome; a planning or polish request does not itself authorize an extra media generation.

Paid submissions are sent once. Preserve the helper's printed `requestId` or `request_id` and the returned task/run ID. After a timeout or uncertain response, query the same task or recover it by its stable ID before considering a new submission. `--wait` performs bounded GET polling; an elapsed wait leaves the original task running. `generated` with `receipt_pending` means the answer exists and billing is pending. `awaiting_payment`, `blocked` or `partial` requires the indicated action and is reported distinctly from completed work.

Never automatically repeat a paid submission. For `429 concurrency_limit`, wait until enough active jobs finish. Reduce the batch if `required` exceeds `limit`. A retry time may be absent. For `429 rate_limit_exceeded`, slow down requests and respect `retry_after` if available. `moderation_unavailable` means the content check could not finish. `billing_sync_unavailable` means the credit balance could not be verified. Check existing tasks before trying again later.

Report the actual terminal state, credit charge when settled, and delivered file or usable output URL. Assets remain owner-scoped; use upload `assetId` for references and workflow inputs. Download signed outputs while accessible, or request a fresh owned asset view. Keep keys in environment/configuration and redact them from errors and shared output.

## Offline resources

`recipes`, `recipe <slug>`, `scenes` and `creative` read the bundled snapshots without a key or network. Their saved settings and prices are starting references; a current catalog/quote determines submission settings and cost. Image Prompts Studio provides additional image templates on the website. Use `models --offline --model nano-banana-3` for offline drafting. Never treat offline access as evidence of plan entitlement.
