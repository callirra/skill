# Prompt polish

Fetch `GET /v1/polish/catalog` to choose a model and `GET /v1/polish/allowance` for the available allowance. The quote uses `POST /v1/polish/price`. Submit `POST /v1/polish` with the same media context and a stable requestId. Read `GET /v1/polish/runs/{id}` for the editable prompt.

```bash
python3 scripts/callirra_api.py polish catalog
python3 scripts/callirra_api.py polish quote --input draft.json
python3 scripts/callirra_api.py polish create --input request.json --request-id polish_example_001 --wait
```
