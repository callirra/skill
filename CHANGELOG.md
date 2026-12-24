# Changelog

## 1.5.5

- Clarify the daily free credit allowance, signup day limit and UTC reset in both READMEs and the video workflow.

## 1.5.4

- Include version-specific prompt limits and fixed output counts in the offline model index. Document single and multiple reference edits for GPT Image 2.6.

## 1.5.3

- Use any active image or video model with sufficient credits, including weekly free credits. Distinguish model access from paid Constellation API access.

## 1.5.2

- Add Kling 4.5 Preview, PixVerse V7 and MAGI-2 to the offline catalog. Refresh MiniMax H3 and Lumen 2.3 Fast settings and the Seedance cost examples.
- Show daily image allowance details in image quotes and balances. Use `generate-image --expected-free-image` to prevent spending credits when the last free task has been used.
- Explain how to recover from `daily_free_images_changed` and remove the retired prompt polishing commands.

## 1.5.1

- Explain generation concurrency, request rate limits and temporary check failures separately. Preserve safe recovery fields and optional counts without repeating submissions.

## 1.5.0

- Add the 70-entry offline model index, single-operation lookup and current Seedance recipe quotes.
- Add video history, resume and download, storyboard assembly, model-aware uploads and signed link refresh.
- Preserve explicit false controls, report pending settlement and recover image request IDs.
- Add a hidden-input API key prompt and a Nano Banana 3 to Seedance workflow.

## 1.4.0

- Add `models --json` for operation discovery and include public error codes in request and upload failures.
- Align image and video controls with the live operation catalog. Preserve video sound, audio references, workflow media processing and prompt polish.
- Remove standalone audio job commands and unsupported image controls.

## 1.3.0

Image and video operations, whole-credit job quotes, and prompt-free image and video tools.

## 1.2.1

- Video discovery and worked scenes use the four current Seedance 2.x model IDs. The six bundled scenes now link to their original atlas prompts and quote the corresponding configuration.

## 1.2.0

- Media generation, asset management, Constellation and dedicated prompt polishing.
- Media polishing uses /v1/polish with stable task IDs, pricing and recovery.
