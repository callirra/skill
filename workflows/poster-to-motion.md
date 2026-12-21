# Last Ferry · a poster that moves

Start with a graphic constraint. The cream paper stays still while one red ferry bends the lines of a printed timetable. Evaluate the type on the still before paying for motion.

## 1 · Quote a still

```sh
python3 scripts/callirra_api.py models --model nano-banana-3 --operation t2i
python3 scripts/callirra_api.py images quote --input examples/nano-poster.json
```

The [example](../examples/nano-poster.json) is a 2:3 poster. For a horizontal film, change `aspect_ratio` to `16:9` and quote again. To compare 1K and 4K, change only `resolution`. Use the exact file the user approved. With a free image quote, use the guard below. If it fails, quote again before agreeing to spend credits. Omit the guard only for an approved paid draft.

```sh
python3 scripts/callirra_api.py generate-image --input examples/nano-poster.json --expected-free-image --request-id ferry_frame_001 --out poster.png
```

Use a fresh request ID for each new design. Check the title letter by letter. For an edit, select `i2i` and supply the owned reference URL in `parameters.image_urls`. Give one change and preserve the ferry silhouette and paper grain. Quote the edit separately.

## 2 · Anchor the opening frame

Use the approved generated URL while valid, or upload the saved file with `upload --file poster.png`. Copy its returned `url` into `frame.json` in place of the placeholder. Confirm `f2v` is available on the account.

```json
{
  "model": "seedance-2.5",
  "operation": "f2v",
  "prompt": "Hold the paper flat. The ferry travels a finger width to the right, bending only two timetable rules into its wake. Keep every letter fixed. Stop all motion for the last second.",
  "parameters": {
    "image_urls": ["REPLACE_WITH_OWNED_URL"],
    "resolution": "720p",
    "duration": 5,
    "audio": false
  }
}
```

```sh
python3 scripts/callirra_api.py videos quote --input frame.json
python3 scripts/callirra_api.py generate-video --input frame.json --wait --out ferry.mp4
```

The second command spends credits. Run it only within the accepted budget. For text-only exploration, [the separate video brief](../examples/seedance-ferry.json) starts without a reference.

## 3 · Deliver

If polling stops, use `task JOB_ID --wait --out ferry.mp4`. Check the first and last frames for text changes. Return the file, job ID and settled charge when available. Use a Constellation video-frame node to extract a still if needed.
