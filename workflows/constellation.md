# Private assets, collections and Constellation

Use the selected server's capability catalog. An active subscription is required for new Constellation operations, including local tools. Work with owned asset IDs; previews and signed URLs are delivery views.

## Organize material

Save `collection.json` as `{"name":"Product campaign"}`:

```bash
python3 scripts/callirra_api.py collections create --input collection.json
python3 scripts/callirra_api.py upload --file product.png --collection <collection-id>
python3 scripts/callirra_api.py assets list --take 20
```

Save `asset-change.json` as `{"title":"Hero reference","favorite":true,"collection_id":"<collection-id>"}` and run `assets update --id <assetId> --input asset-change.json`. For batch organization, `assets organize` accepts `{"ids":["<assetId>"],"favorite":true,"collection_id":"<collection-id>"}`. Removing a collection preserves files; deleting assets is a separate user-requested action.

## Save and run a graph

```bash
python3 scripts/callirra_api.py workflow catalog
```

Start from a returned template and supported node settings. Replace its empty asset slots with actual owned IDs. Save `project.json` as `{"name":"Product campaign","graph":<complete-graph>}`:

```bash
python3 scripts/callirra_api.py workflow create --input project.json --request-id campaign_project_001
python3 scripts/callirra_api.py workflow project --id <project-id>
```

For AI drafting, `workflow plan --id <project-id> --input plan.json --request-id campaign_plan_001 --wait` uses `{"instruction":"Turn this product image into a portrait video with the supplied audio track.","modelId":"<available-model-id>","locale":"en"}`. Check the planning cost separately. Review the draft and save it with `workflow update` using `{name,graph,revision}`; a plan does not automatically run media.

Quote the saved graph by writing `graph.json` as `{"graph":<saved-graph>}`:

```bash
python3 scripts/callirra_api.py workflow quote --input graph.json
```

After approval, save `accepted-run.json` with the returned `graphHash` and an approved `maximumCredits`. Add `targetNodeId` only when requesting a partial target. Submit once:

```bash
python3 scripts/callirra_api.py workflow run --id <project-id> --input accepted-run.json --request-id campaign_run_001 --wait
python3 scripts/callirra_api.py workflow status --id <run-id> --wait
```

The worker checks remaining approved credits before each new paid step. Estimated dependent costs can change the next step's admission; preserve completed output at blocked/partial states. Cancellation stops unsubmitted steps, while an accepted model task may still finish and remain owned by the user.

## Run a deterministic tool directly

For resizing an existing image, save `resize.json`:

```json
{
  "kind": "image-resize",
  "config": {"width":1080,"height":1080,"fit":"contain","format":"png"},
  "inputs": {"image":"<owned-image-assetId>"}
}
```

```bash
python3 scripts/callirra_api.py workflow tools --input resize.json --request-id campaign_resize_001 --wait
```

Other kinds are `video-trim`, `video-resize`, `video-frame`, `audio-extract`, `audio-trim`, `audio-pad`, `audio-mix`, `video-join`. Read their actual ports and config from the catalog. These media tools currently consume no generation credits, create owned results and preserve originals. Reusing a completed result in another graph avoids regenerating that asset.
