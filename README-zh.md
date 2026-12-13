# Callirra 创作平台 Skill

面向 AI Agent 的技能包与零依赖 Python 工具，支持 Callirra 图片、视频、提示词润色、私有资产与 Constellation 星图。可用于 Codex、Claude Code、Cursor 等支持 Skill 的运行时。

[English](README.md) · [官网](https://callirra.com) · [接口与命令参考](references/callirra-api-reference.md)


[完整模型与操作表](references/models.md) · [Nano Banana 3 提示词图鉴](https://github.com/callirra/nano-banana-3-prompt-atlas) · [获取 API 密钥](https://callirra.com/settings/apikeys)

试试让 Agent 完成这件事

> 用 Nano Banana 3 画一张末班渡轮的双色海报。先报 1K 和 4K 的积分差价，选 1K 出草图。确认画面以后，再以海报为首帧，用 Seedance 2.5 做 5 秒片头。每个步骤都保留任务编号。

离线目录涵盖 26 个图片模型、36 个视频模型、8 个工具和 175 种操作。使用密钥查询实时目录，确认权限、参考素材要求和积分。

## 安装与配置

```sh
npx skills add callirra/skill --all
```

也可以手动安装。需要 Python 3.10 或以上。从 [Skill 页面](https://callirra.com/skill) 下载并解压 ZIP，将 `callirra-media-generator-skill` 文件夹放入 Agent 的本地技能目录，按 Agent 的说明重新加载技能。Python 工具只使用标准库。

进入技能目录运行。使用 `CALLIRRA_API_KEY` 环境变量，或保存一次密钥：

```bash
python3 scripts/callirra_api.py setup-api-key
python3 scripts/callirra_api.py capabilities
python3 scripts/callirra_api.py --help
```

在 Callirra 账户创建 API Key，`CALLIRRA_API_BASE` 可选择服务器。提交任务前，请查询所连服务器的能力与模型目录。本版内置网站提示词配方与场景配方的离线快照。

## 生成与复用

```bash
python3 scripts/callirra_api.py models --json
python3 scripts/callirra_api.py balance
python3 scripts/callirra_api.py models --model nano-banana-3 --operation t2i
python3 scripts/callirra_api.py images quote --input examples/nano-poster.json
python3 scripts/callirra_api.py videos quote --input examples/seedance-ferry.json
```

查看两笔独立报价后，只提交你需要的任务。新图片任务使用新的请求标识。

```bash
python3 scripts/callirra_api.py generate-image --input examples/nano-poster.json --request-id ferry_draft_001 --out poster.png
python3 scripts/callirra_api.py generate-video --input examples/seedance-ferry.json --wait --out ferry.mp4
```

Seedance 2.x 生成需要 Starter 或更高档有效订阅。 [当前生成费率](https://callirra.com/zh/credit-costs)

现代接口使用 UTF-8 JSON 文件，字段与接口一致：

```bash
python3 scripts/callirra_api.py polish catalog
python3 scripts/callirra_api.py polish quote --input polish.json
python3 scripts/callirra_api.py polish create --input accepted-polish.json --request-id polish_example_001 --wait
python3 scripts/callirra_api.py assets list --take 20
python3 scripts/callirra_api.py collections create --input collection.json
python3 scripts/callirra_api.py workflow catalog
python3 scripts/callirra_api.py workflow quote --input graph.json
python3 scripts/callirra_api.py workflow run --id <项目ID> --input accepted-run.json --request-id workflow_example_001 --wait
```

星图工作流要求有效订阅。润色按固定报价使用积分，并可优先使用订阅每日专用额度。使用 `models` 查看模型 ID，使用 `models --json` 查看操作参数。费用以 `images quote` 或 `videos quote` 返回的 `credits` 为准。余额、用量和视频预留额度均以积分显示。请求字段、筛选、状态与恢复方式见接口参考。

`429 concurrency_limit` 表示当前可用的并发名额不足，等已有任务完成后再提交。此时可能没有预计等待时间。`429 rate_limit_exceeded` 表示请求过密，请降低请求频率，并遵守返回的 `retry_after`（如有）。助手不会自动重投付费请求。更多处理方式见[错误说明](references/callirra-api-reference.md#request-errors)。

付费请求只提交一次。超时后保留请求 ID 和任务 ID，使用 `--wait` 在限定时间内查询原任务。润色和 AI 规划提供草稿，生成图片或视频需要单独提交。

## 离线创意资料

```bash
python3 scripts/callirra_api.py models --offline --model seedance-2.5
python3 scripts/callirra_api.py recipes --limit 10
python3 scripts/callirra_api.py recipe bridge-pursuit-headlights
python3 scripts/callirra_api.py scenes
python3 scripts/callirra_api.py creative
```

上述命令读取随包快照，无需密钥或网络。提示词与历史参数可作起点，提交前刷新模型能力和报价。使用 `polish quote` 和 `polish create` 润色提示词。

## 文件与验证

`SKILL.md` 路由到具体工作流，`scripts/callirra_api.py` 为 Python 工具，`references/` 提供接口说明与离线资料，`workflows/` 保存实际操作示例。

```bash
python3 -m unittest discover -s tests -v
```

[开发者 API](https://callirra.com/docs/developer-api) · [CLI](https://github.com/callirra/cli) · [MCP](https://github.com/callirra/mcp) · [提示词库](https://callirra.com/zh/seedance-prompt-library)。MIT。
