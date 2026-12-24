# Callirra Creative Platform Skill

Create a poster with [Nano Banana 3](https://callirra.com/nano-banana-3), animate it in [Seedance 2.5](https://callirra.com/seedance2.5) and reuse the result in a Constellation workflow. This agent skill works with Codex, Claude Code and Cursor. The included Python helper also runs in a terminal.

[中文](README-zh.md) · [Website](https://callirra.com) · [API and command reference](references/callirra-api-reference.md)

[Model index](references/models.md) · [Nano Banana 3 Prompt Atlas](https://github.com/callirra/nano-banana-3-prompt-atlas) · [Get an API key](https://callirra.com/settings/apikeys)

Try this with your agent

> Design a two-ink poster for the last ferry. Compare the cost of 1K and 4K in Nano Banana 3, then draft at 1K. After I approve the poster, use it as the opening frame of a five-second Seedance 2.5 title sequence. Keep each task ID.

The offline guide covers 26 image models, 39 video models and 8 tools across 183 operations. Use your live model list to check access, input requirements and settings.

## Compare a shot before you render

Try the same [cable car motion test](workflows/video-generation.md) with three models. Each request asks for a five-second 16:9 video from text with no reference material. The first three rows share the same prompt and 1080p resolution.

| Model and sample request | Size | Credits per second | Job credits | Max monthly share |
| --- | --- | ---: | ---: | ---: |
| [Kling 4.5 Preview](examples/kling-cable-car.json) | 1080p | 9.92648 | 50 | $0.437 |
| [PixVerse V7](examples/pixverse-cable-car.json) | 1080p | 5.68 | 28 | $0.245 |
| [MAGI-2](examples/magi-cable-car.json) | 1080p | 4 | 20 | $0.175 |
| [Seedance 2.5](examples/seedance-ferry.json) | 720p | 10.8 | 54 | $0.472 |

These examples use the December 22, 2026 catalog. Callirra rounds the entire task once. The last column estimates each job's share of a fully used [Max monthly plan](https://callirra.com/pricing) at its regular $69.90 for 8,000 credits. All active image and video models accept free credits. Free accounts receive up to 18 credits on signup day and 15 per day after that. Unused free credits expire at 00:00 UTC each day. Review the quote for your selected settings. [Check current rates](https://callirra.com/credit-costs).

## Install and configure

```sh
npx skills add callirra/skill --all
```

For a manual install, use the Skill ZIP. Use Python 3.10 or later. Extract the ZIP from the [Skill page](https://callirra.com/skill) and place the `callirra-media-generator-skill` folder in your agent's local skills directory. Reload skills as your agent requires. The Python helper uses the standard library.

Run the helper from the installed skill directory. Use `CALLIRRA_API_KEY` or save your key once with the hidden input prompt.

```bash
python3 scripts/callirra_api.py setup-api-key
python3 scripts/callirra_api.py capabilities
python3 scripts/callirra_api.py --help
```

Create an API key in your Callirra account. `CALLIRRA_API_BASE` selects the server. Check its capability and model catalogs before submitting work. This release carries the website's prompt and scene recipes as an offline snapshot.

## Create and reuse

```bash
python3 scripts/callirra_api.py models --json
python3 scripts/callirra_api.py balance
python3 scripts/callirra_api.py models --model nano-banana-3 --operation t2i
python3 scripts/callirra_api.py images quote --input examples/nano-poster.json
python3 scripts/callirra_api.py videos quote --input examples/seedance-ferry.json
python3 scripts/callirra_api.py videos quote --input examples/kling-cable-car.json
python3 scripts/callirra_api.py videos quote --input examples/pixverse-cable-car.json
python3 scripts/callirra_api.py videos quote --input examples/magi-cable-car.json
```

These commands only read settings and prices. The next two commands submit independent jobs. Give each new image request a unique ID. For the full poster-to-video sequence, use [Last Ferry](workflows/poster-to-motion.md).

```bash
python3 scripts/callirra_api.py generate-image --input examples/nano-poster.json --expected-free-image --request-id ferry_draft_001 --out poster.png
python3 scripts/callirra_api.py generate-video --input examples/seedance-ferry.json --wait --out ferry.mp4
```

## Protect the daily image allowance

An image quote shows `credits`, `uses_daily_free_image` and `daily_free_images.remaining`. Every image generation model and resolution qualifies. The website, API and workflows share a daily limit that resets at 00:00 UTC. A multi-image task counts once. Videos and separate media tools have their own prices.

| Plan | Starter | Pro | Max | Max-L | Max-XL | Max-XXL |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Included image tasks per day | 5 | 15 | 30 | 50 | 70 | 100 |

The image command above spends a free task only. A quote leaves the slot available to other jobs. If they use it first, the guard stops the request with `409 daily_free_images_changed`. Quote again. Omit the flag only if the paid cost is approved. For [Nano Banana 3](https://callirra.com/nano-banana-3), a paid 1K/4K/8K still costs 1/5/14 credits respectively.

## Organize assets and run workflows

Use UTF-8 JSON objects with exact endpoint fields. Replace example IDs and provide your own input files as described in [the workflow guide](workflows/constellation.md).

```bash
python3 scripts/callirra_api.py assets list --take 20
python3 scripts/callirra_api.py collections create --input collection.json
python3 scripts/callirra_api.py workflow catalog
python3 scripts/callirra_api.py workflow quote --input graph.json
python3 scripts/callirra_api.py workflow run --id PROJECT_ID --input accepted-run.json --request-id workflow_example_001 --wait
```

Constellation requires an active subscription. Use `models` for a short list of IDs and `models --json` for operation settings. Read `credits` from `images quote` or `videos quote`. The helper displays balances, usage and video reservations in credits.

For `429 concurrency_limit`, wait for running jobs to finish before submitting again. A retry time may be absent. For `429 rate_limit_exceeded`, slow down requests and honor `retry_after` when supplied. The helper never automatically repeats a paid request. See the [error guide](references/callirra-api-reference.md#request-errors) for recovery steps.

Preserve the request ID and task ID after a timeout. The `--wait` option follows the same task with bounded GET polling. Review the editable plan before submitting a workflow run.

## Offline creative resources

```bash
python3 scripts/callirra_api.py models --offline --model seedance-2.5
python3 scripts/callirra_api.py recipes --limit 10
python3 scripts/callirra_api.py recipe bridge-pursuit-headlights
python3 scripts/callirra_api.py scenes
python3 scripts/callirra_api.py creative
```

These commands read the bundled catalog, 162 prompt recipes and six scene examples without a key or network. Use their prompts as starting points, then refresh capabilities and prices.

## Contents and validation

`SKILL.md` routes agents to focused workflows. `scripts/callirra_api.py` implements the helper, `references/` holds the API guide and offline resources, and `workflows/` contains creation examples.

```bash
python3 -m unittest discover -s tests -v
```

[Developer API](https://callirra.com/docs/developer-api) · [CLI](https://github.com/callirra/cli) · [MCP](https://github.com/callirra/mcp) · [Prompt Atlas](https://callirra.com/seedance-prompt-library). MIT.
