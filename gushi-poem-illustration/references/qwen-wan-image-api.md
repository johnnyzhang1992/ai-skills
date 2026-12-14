# 千问／万相文生图 API（token-plan 网关）

除了即梦 CLI（`dreamina-canvas`，模型 `seedream_5.5`），本机还有一套**通义千问／万相**的文生图通道。两边画法不同，可以按需选。

## 网关与鉴权

| 项 | 值 |
|---|---|
| 网关 | `https://token-plan.maas.qianwenaiapi.com/api/v1` |
| 鉴权 | `Authorization: Bearer <key>`，key 取自 `~/.pi/agent/auth.json` 的 `qwen-token-plan-cn.key` |
| 端点 | `POST /services/aigc/image-generation/generation` |
| 必加头 | `X-DashScope-Async: enable`（异步任务） |
| 轮询 | `GET /tasks/<task_id>`，返回 `output.task_status`（PENDING／RUNNING／SUCCEEDED／FAILED） |
| 请求体 | `input.messages[{role:"user", content:[{text:"……"}]}]`，**不是** `input.prompt` |
| 出图 | `output.choices[0].message.content[0].image`，是 **24 小时有效的 OSS URL**，要立刻下载转存 |

### 三个实测可用的模型

| 模型 | 状态 | 尺寸 | 耗时 | 画法 |
|---|---|---|---|---|
| **`qwen-image-3.0-pro`** | ✓ 实测可用 | 1536×2688（9:16） | **约 64–68 秒** | **雪面平涂、瓦楞细线，最接近“工笔淡彩”**；画面偏亮 |
| **`wan2.7-image`** | ✓ 实测可用 | 1536×2688（9:16） | **约 17 秒** | 水彩感更重、偏写实；景别更稳 |
| **`wan2.7-image-pro`** | ✓ 在目录里，未测 | 支持 4K | — | 同 wan2.7，效果更强 |

### 三个模型同题实测（2026-12-14）

同一份提示词（《冬晚对雪忆胡居士家》帧三，601 字，含院墙／檐口／屋脊的米数比例与 35° 俯角），同尺寸 1536×2688：

| 模型 | 耗时 | 平均亮度 | 高光（>230） | usage 回执 |
|---|---|---|---|---|
| `qwen-image-3.0-pro` | **64–68 s** | 160 | 3.2% | `image_count 1`／`input_tokens 1005`／`total 1007` |
| `wan2.7-image` | **17 s** | **196** | **20.2%** | `image_count 1`／`input_tokens 2887`／`total 2889` |
| `wan2.7-image-pro` | **21 s** | **101** | 4.6% | `image_count 1`／`input_tokens 2887`／`total 2889` |

**计费字段里没有金额**，只有上面这些计量。同一个提示词，qwen 记 1005 token、两个 wan 各记 2887（wan 的 token 计法不同，疑把图算进去了）。价格差必须看账单页，回执看不出来。

画面差异（同一句提示词）：

| | qwen-image-3.0-pro | wan2.7-image | wan2.7-image-pro |
|---|---|---|---|
| 画法 | 平涂＋细线，**最像工笔淡彩** | 水彩写实，笔触最松 | **最工整**，瓦楞砖缝门钉清楚，接近界画 |
| 亮度 | 160 | **196（最亮）** | **101（本来就在我们的暗调区间）** |
| 院墙 vs 房 | 墙矮、屋脊压过高 ✓ | 墙偏高、房子显矮 | ✓ 墙矮、正房高 |
| 院门 | 有、三级台阶 ✓ | 有，被树挡住一半 | ✓✓ 门屋完整、台阶清楚 |
| 巷与门的逻辑 | 巷贴墙、门通巷 ✓ | 院子像被抬高，巷子在下方 | ✓ 关系最清楚 |
| 竹／石／缸／柴 | 全在 | 柴少、石小 | 缸石在，竹偏少 |
| 微缩模型感 | 轻 | **最强（俯角高＋亮）** | **最弱** |

**选型结论**：要「工笔淡彩」→ qwen（最慢）；要「快、但必须调色」→ wan2.7-image；要「一次就对、几乎不用调色」→ **wan2.7-image-pro**（21 秒，亮度 101 直接落在暗调区间，省掉调色与重抽）。

与 seedream_5.5（即梦）比：seedream 15–20 s、景别更松、画法偏水彩写实；qwen 只露一间半正房（俯角贴太近）、但画法最贴目标。

## 可调参数

| 参数 | 说明 |
|---|---|
| `parameters.size` | `1K`／`2K`，或 `宽*高`；qwen-image-3.0 系列 512×512–2048×2048，**总像素**不超过 2048×2048；比例 1:8–8:1 |
| `parameters.n` | 张数，1–4（wan2.7）／1–6（qwen-image） |
| `parameters.enable_sequential` | **组图模式**，仅 wan2.7 系列；`n` 最多 12，一次出有连贯性的多张 |
| `parameters.thinking_mode` | 思考模式，仅 wan2.7 系列，默认开；开组图时不可用 |
| `parameters.color_palette` | **自定义配色**：3–10 个 `{hex, ratio}`，ratio 之和 100.00%；仅 wan2.7 系列 |
| `parameters.bbox_list` | **选区编辑**：每图最多 2 个 `[x1,y1,x2,y2]`，绝对像素；局部改图用这个，比整张重画省 |
| `parameters.prompt_extend` | 智能改写，qwen-image 系列支持；**wan2.7 不支持**（传了会报错） |
| `parameters.seed` | 0–2147483647 |

「色调用色卡锁死」是我们最缺的能力——比反复写“色调偏冷”硬得多：

```json
"color_palette": [
  {"hex": "#2A3A47", "ratio": "45.00%"},
  {"hex": "#C8CDD2", "ratio": "30.00%"},
  {"hex": "#7E93A6", "ratio": "15.00%"},
  {"hex": "#6B5B4B", "ratio": "10.00%"}
]
```

## 三条走不通的路（省得再试）

| 路径／模型 | 结果 |
|---|---|
| `https://maas.qianwenaiapi.com/api/v1`（文档默认地址） | **401 InvalidApiKey**——token-plan 的 key 不认这个域名 |
| `/compatible-mode/v1/images/generations` ＋ `prompt` | **400 `url error, please check url!`**——万相 2.7 不走 OpenAI 那套 images 接口 |
| `qwen-image-2.1-pro`／`qwen-image-2.1-turbo` | **404 Model not exist**——文档里有，但这把 key 的目录里没有 |

`/models` 返回的 24 个模型里，跟图有关的只有：`qwen-image-3.0-pro`、`wan2.7-image`、`wan2.7-image-pro`、`wan3.0-video`（视频）、`happywan`（未测）。

## 一次完整的调用

```bash
KEY=$(python3 -c "import json;print(json.load(open('$HOME/.pi/agent/auth.json'))['qwen-token-plan-cn']['key'])")
B="https://token-plan.maas.qianwenaiapi.com/api/v1"

# 1) 提交
cat > /tmp/req.json <<JSON
{"model":"qwen-image-3.0-pro",
 "input":{"messages":[{"role":"user","content":[{"text":"提示词"}]}]},
 "parameters":{"size":"1536*2688","n":1}}
JSON
TID=$(curl -s -X POST "$B/services/aigc/image-generation/generation" \
  -H "Authorization: Bearer $KEY" -H "X-DashScope-Async: enable" \
  -H "Content-Type: application/json" --data-binary @/tmp/req.json \
  | python3 -c "import sys,json;print(json.load(sys.stdin)['output']['task_id'])")

# 2) 轮询
while :; do
  curl -s "$B/tasks/$TID" -H "Authorization: Bearer $KEY" -o /tmp/q.json
  ST=$(python3 -c "import json;print(json.load(open('/tmp/q.json'))['output']['task_status'])")
  [ "$ST" = "SUCCEEDED" ] || [ "$ST" = "FAILED" ] && break
  sleep 4
done

# 3) 立刻下载（URL 24 小时后失效）
URL=$(python3 -c "import json;d=json.load(open('/tmp/q.json'));print(d['output']['choices'][0]['message']['content'][0]['image'])")
curl -s -o out.png "$URL"
```

## 计费：口径未定，先少量试

回执里两套计量同时存在，且**没有金额字段**：

```json
"usage": {"image_count": 1, "input_tokens": 1005, "output_tokens": 2, "total_tokens": 1007, "size": "1536*2688"}
```

文档写的是“费用 = 单价 × 成功生成的图像张数”“调用万相模型时账户需有可用余额”，**看起来按张结算、token 只是顺带记录**；但 token-plan 是额度制，实际扣的是额度还是 token 尚未核实（2026-12-14 未核）。

**未核实前别批量跑**——一次组图 12 张、或连续重抽，都可能是笔不小的开销。

## 分工建议

| 需求 | 用哪个 |
|---|---|
| 构图要稳（一屏装下院门／正房／厢房／竹石缸柴） | `wan2.7-image`（快 4 倍，景别更松） |
| 画法要“工笔淡彩” | `qwen-image-3.0-pro` |
| 一句话出四帧、要人物与画风连贯 | `wan2.7-image` + `enable_sequential` |
| 只改一处（去掉包袱、挪炭盆） | `wan2.7-image` + `bbox_list` |
| 色调要锁死 | `wan2.7-image` + `color_palette` |
| 画面里要有准确的中文 | `qwen-image-3.0-pro`（文字渲染是它的强项） |