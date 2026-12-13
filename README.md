# Callirra Creative Platform Skill

An AI Agent skill and zero-dependency Python helper for Callirra images, video, prompt polishing, private assets and Constellation workflows. Works with skill-enabled agents including Codex, Claude Code and Cursor.

[中文](README-zh.md) · [Website](https://callirra.com) · [API and command reference](references/callirra-api-reference.md)


[Model index](references/models.md) · [Nano Banana 3 Prompt Atlas](https://github.com/callirra/nano-banana-3-prompt-atlas) · [Get an API key](https://callirra.com/settings/apikeys)

Try this with your agent

> Design a two-ink poster for the last ferry. Compare the cost of 1K and 4K in Nano Banana 3, then draft at 1K. After I approve the poster, use it as the opening frame of a five-second Seedance 2.5 title sequence. Keep each task ID.

The offline guide covers 26 image models, 36 video models and 8 tools across 175 operations. Use your live model list to check access, input requirements and settings.

## Install and configure

```sh
npx skills add callirra/skill --all
```

For a manual install, use the Skill ZIP. Use Python 3.10 or later. Extract the ZIP from the [Skill page](https://callirra.com/skill) and place the `callirra-media-generator-skill` folder in your agent's local skills directory. Reload skills as your agent requires. The Python helper uses the standard library.

Run the helper from the installed skill directory. Use `CALLIRRA_API_KEY` or save your key once:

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
```

These are two independent quotes. Submit only the jobs you want. Give each new image request a unique ID.

```bash
python3 scripts/callirra_api.py generate-image --input examples/nano-poster.json --request-id ferry_draft_001 --out poster.png
python3 scripts/callirra_api.py generate-video --input examples/seedance-ferry.json --wait --out ferry.mp4
```

Seedance 2.x generation requires an active Starter or higher subscription. [Current generation rates](https://callirra.com/credit-costs)

Modern commands use UTF-8 JSON input files with exact endpoint fields:

```bash
python3 scripts/callirra_api.py polish catalog
python3 scripts/callirra_api.py polish quote --input polish.json
python3 scripts/callirra_api.py polish create --input accepted-polish.json --request-id polish_example_001 --wait
python3 scripts/callirra_api.py assets list --take 20
python3 scripts/callirra_api.py collections create --input collection.json
python3 scripts/callirra_api.py workflow catalog
python3 scripts/callirra_api.py workflow quote --input graph.json
python3 scripts/callirra_api.py workflow run --id <project-id> --input accepted-run.json --request-id workflow_example_001 --wait
```

Constellation requires an active subscription. Polish has its own fixed prices and subscriber daily allowance. Use `models` for a short list of IDs and `models --json` for operation settings. Read `credits` from `images quote` or `videos quote`. The helper displays balances, usage and video reservations in credits. See the reference for payloads, filters, actions, recovery and billing states.

For `429 concurrency_limit`, wait for running jobs to finish before submitting again. A retry time may be absent. For `429 rate_limit_exceeded`, slow down requests and honor `retry_after` when supplied. The helper never automatically repeats a paid request. See the [error guide](references/callirra-api-reference.md#request-errors) for recovery steps.

Each paid request is submitted once. Preserve its request ID and task ID after a timeout; `--wait` follows the same task with bounded GET polling. AI polish and plans return drafts; media generation remains a separate action.

## Offline creative resources

```bash
python3 scripts/callirra_api.py models --offline --model seedance-2.5
python3 scripts/callirra_api.py recipes --limit 10
python3 scripts/callirra_api.py recipe bridge-pursuit-headlights
python3 scripts/callirra_api.py scenes
python3 scripts/callirra_api.py creative
```

These commands read bundled snapshots without a key or network. Use their prompts as starting points, then refresh current capabilities and prices. Use `polish quote` and `polish create` to refine prompts.

## Contents and validation

`SKILL.md` routes agents to focused workflows. `scripts/callirra_api.py` implements the helper, `references/` holds the API guide and offline resources, and `workflows/` contains creation examples.

```bash
python3 -m unittest discover -s tests -v
```

[Developer API](https://callirra.com/docs/developer-api) · [CLI](https://github.com/callirra/cli) · [MCP](https://github.com/callirra/mcp) · [Prompt Atlas](https://callirra.com/seedance-prompt-library). MIT.
