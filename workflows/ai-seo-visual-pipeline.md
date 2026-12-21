# AI SEO Visual Pipeline

Generate a consistent set of images for an SEO article or landing page.

1. Generate an article outline or key section topics.
2. For each section, pick a composition from the [Nano Banana 3 Prompt Atlas](https://github.com/callirra/nano-banana-3-prompt-atlas) and adapt its prompt to the section.
3. Quote each image and check the combined budget before creating the cover. The website, API and workflows share the same daily image tasks. Use `--expected-free-image` for a free-only run. If the daily allowance runs out, stop and refresh the remaining quotes.
   ```bash
   python3 scripts/callirra_api.py generate-image \
     --model nano-banana-3 \
     --prompt "<cover prompt>" \
     --operation t2i \
     --expected-free-image \
     --out ./cover.png
   ```
4. Generate supporting section images with the same style keywords.
5. Keep a consistent style by reusing one style block across prompts.
