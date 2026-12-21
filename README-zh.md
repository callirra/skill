# Callirra 创作平台 Skill

用 [Nano Banana 3](https://callirra.com/zh/nano-banana-3) 画海报，用 [Seedance 2.5](https://callirra.com/zh/seedance2.5) 做片头，再把成片放进星图工作流继续创作。这个 Skill 适用于 Codex、Claude Code 和 Cursor，也可以直接在终端运行附带的 Python 工具。

[English](README.md) · [官网](https://callirra.com) · [接口与命令参考](references/callirra-api-reference.md)

[完整模型与操作表](references/models.md) · [Nano Banana 3 提示词图鉴](https://github.com/callirra/nano-banana-3-prompt-atlas) · [获取 API 密钥](https://callirra.com/settings/apikeys)

试试让 Agent 完成这件事

> 用 Nano Banana 3 画一张末班渡轮的双色海报。先报 1K 和 4K 的积分差价，选 1K 出草图。确认画面以后，再以海报为首帧，用 Seedance 2.5 做 5 秒片头。每个步骤都保留任务编号。

离线目录涵盖 26 个图片模型、39 个视频模型、8 个工具和 183 种操作。使用密钥查询实时目录，确认权限、参考素材要求和积分。

## 提交前先比较同一镜头的成本

用三款新模型试拍[缆车穿过塔架](workflows/video-generation.md)。下表均按 5 秒、16:9、纯文生视频、无参考素材计算。前三项使用同一提示词和 1080p 分辨率。

| 模型与示例文件 | 分辨率 | 每秒积分 | 整单积分 | Max 月付折合 |
| --- | --- | ---: | ---: | ---: |
| [Kling 4.5 Preview](examples/kling-cable-car.json) | 1080p | 9.92648 | 50 | $0.437 |
| [PixVerse V7](examples/pixverse-cable-car.json) | 1080p | 5.68 | 28 | $0.245 |
| [MAGI-2](examples/magi-cable-car.json) | 1080p | 4 | 20 | $0.175 |
| [Seedance 2.5](examples/seedance-ferry.json) | 720p | 10.8 | 54 | $0.472 |

示例使用 2026 年 12 月 22 日的目录，整单合计后四舍五入。美元金额按 [Max 常规月付](https://callirra.com/zh/pricing) $69.90、8,000 积分全部用完估算。Seedance 2.x、Kling 4.0、Kling 4.5 Preview、Vidu Q4 Preview、PixVerse V7 和 MAGI-2 需要有效的 Starter 或更高档订阅。[查看当前费率](https://callirra.com/zh/credit-costs)。

## 安装与配置

```sh
npx skills add callirra/skill --all
```

也可以手动安装。需要 Python 3.10 或以上。从 [Skill 页面](https://callirra.com/skill) 下载并解压 ZIP，将 `callirra-media-generator-skill` 文件夹放入 Agent 的本地技能目录，按 Agent 的说明重新加载技能。Python 工具只使用标准库。

进入技能目录运行。可以使用 `CALLIRRA_API_KEY` 环境变量，也可以在工具的隐藏输入框中保存密钥。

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
python3 scripts/callirra_api.py videos quote --input examples/kling-cable-car.json
python3 scripts/callirra_api.py videos quote --input examples/pixverse-cable-car.json
python3 scripts/callirra_api.py videos quote --input examples/magi-cable-car.json
```

上面的命令只查询配置和报价。下面两条命令分别发起独立的生成任务。每次新建图片任务都要使用新的请求标识。要将海报用作视频首帧，请参考[末班渡轮工作流](workflows/poster-to-motion.md)。

```bash
python3 scripts/callirra_api.py generate-image --input examples/nano-poster.json --expected-free-image --request-id ferry_draft_001 --out poster.png
python3 scripts/callirra_api.py generate-video --input examples/seedance-ferry.json --wait --out ferry.mp4
```

## 避免免费生图次数耗尽后意外扣分

图片报价会返回积分 `credits`、本次是否使用免费次数 `uses_daily_free_image` 和剩余次数 `daily_free_images.remaining`。所有生图模型和分辨率都能使用免费次数，单任务多图只占一次。网页、API 和星图共享同一额度，每天 UTC 00:00 重置。视频生成和独立工具另行计费。

| 套餐 | Starter | Pro | Max | Max-L | Max-XL | Max-XXL |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 每日免费生图次数 | 5 | 15 | 30 | 50 | 70 | 100 |

上面的图片命令只允许使用免费次数。查询报价不会预占次数，若最后一次被其他任务用完，工具会收到 `409 daily_free_images_changed` 并停止。请重新报价，确认愿意付费后再移除 `--expected-free-image`。付费时，[Nano Banana 3](https://callirra.com/zh/nano-banana-3) 的 1K、4K、8K 每张分别消耗 1、5、14 积分。

## 整理素材与运行工作流

请求文件使用 UTF-8 JSON 对象。按[工作流指南](workflows/constellation.md)准备自己的文件并替换示例 ID。

```bash
python3 scripts/callirra_api.py assets list --take 20
python3 scripts/callirra_api.py collections create --input collection.json
python3 scripts/callirra_api.py workflow catalog
python3 scripts/callirra_api.py workflow quote --input graph.json
python3 scripts/callirra_api.py workflow run --id PROJECT_ID --input accepted-run.json --request-id workflow_example_001 --wait
```

星图工作流需要有效订阅。使用 `models` 查看模型 ID，使用 `models --json` 查看操作参数。费用以 `images quote` 或 `videos quote` 返回的 `credits` 为准。余额、用量和视频预留额度均以积分显示。请求字段、筛选、状态与恢复方式见接口参考。

`429 concurrency_limit` 表示当前可用的并发名额不足，等已有任务完成后再提交。此时可能没有预计等待时间。`429 rate_limit_exceeded` 表示请求过密，请降低请求频率，并遵守返回的 `retry_after`（如有）。助手不会自动重投付费请求。更多处理方式见[错误说明](references/callirra-api-reference.md#request-errors)。

付费请求只提交一次。超时后保留请求 ID 和任务 ID，使用 `--wait` 在限定时间内查询原任务。星图规划会先提供可编辑的草稿，确认后再提交生成。

## 离线创意资料

```bash
python3 scripts/callirra_api.py models --offline --model seedance-2.5
python3 scripts/callirra_api.py recipes --limit 10
python3 scripts/callirra_api.py recipe bridge-pursuit-headlights
python3 scripts/callirra_api.py scenes
python3 scripts/callirra_api.py creative
```

上述命令可以读取随包目录、162 条提示词和 6 个场景示例，无需密钥或网络。可先参考这些设置，提交前再刷新模型能力和报价。

## 文件与验证

`SKILL.md` 路由到具体工作流，`scripts/callirra_api.py` 为 Python 工具，`references/` 提供接口说明与离线资料，`workflows/` 保存实际操作示例。

```bash
python3 -m unittest discover -s tests -v
```

[开发者 API](https://callirra.com/docs/developer-api) · [CLI](https://github.com/callirra/cli) · [MCP](https://github.com/callirra/mcp) · [提示词库](https://callirra.com/zh/seedance-prompt-library)。MIT。
