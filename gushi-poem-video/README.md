# gushi-poem-video · 古诗词竖屏成片流水线

一首诗进来，一条 20–30 秒的 1080×1920 成片出去。
**同时优化四件事：少花时间、少花积分、少花 token、少返工。**

姊妹技能 `gushi-poem-illustration` 管「怎么把诗画对」，本技能管「怎么把图做成片」，
并为视频场景重写了锚点规则、音频选型与字幕架构。

## 什么时候用 / 什么时候别用

**用**：已经有（或即将有）**一首诗**的一组配图，要推进到 1080×1920 竖屏成片 ——
含 i2v、旁白、环境声、透明字幕层、封面、尾帧全文卡。
**别用**：讲一个人的一生（→ `poet-life-video`）、只要静态图（→ `gushi-poem-illustration`）。

**姊妹技能 `gushi-poem-illustration` 管「诗 → 图」**，本技能管「图 → 成片」，
并为视频场景重写了锚点规则、音频选型与字幕架构。

**要即梦**（图 / i2v / 旁白都扣分）＋ **重度依赖 ffmpeg**。
排字字体 **Kaiti**（`Kaiti.ttc` index 3 = Kaiti SC Bold）——
剪映没有这支字体，所以字幕必须走透明 PNG 叠层，不能交给剪映的文字工具。

## 装

```bash
git clone git@github.com:johnnyzhang1992/ai-skills.git
ln -sfn ~/ai-skills/gushi-poem-video ~/.workbuddy/skills/gushi-poem-video
```

需要 `ffmpeg`、`Pillow`，以及已登录的 `dreamina-canvas` CLI。
可选：**Node 22.19+ 与 chrome-headless-shell**（路线 B HyperFrames 渲染，见 `references/assembly.md` 顶部）。
不装也能走路线 A；`templates/gsap.min.js` 已随技能入库，渲染不依赖 CDN。

## ⛔ 第一铁律

**未经用户明确同意，不得提交任何扣积分的生成任务。**
建节点一律不带 `--run`，标题写「待生成」，交用户点。

## 流程

```
0 定岔路 → 1 读诗 → 2 验锚点 → 3 基线帧⚠ → 4 图片节点 → 5 你点生成⚠
                                                      ↓
        6 旁白+环境声（与 2–5 并行）→ 7 封面/尾帧/字幕（0 分）→ 8 合成
```

| 步 | 文档 | 脚本 |
|---|---|---|
| 0 岔路 | `references/pipeline.md` | — |
| 1 读诗分帧 | `references/storyboard.md` | — |
| 2–3 锚点基线 | `references/style-anchor.md` | `check.py --anchor` |
| 4 提示词 | `references/prompt-writing.md` | `templates/拼提示词.py` |
| 5 建节点取图 | `references/pitfalls.md` | `canvas.py` |
| 6 音频 | **`references/audio.md`** | `measure_audio.py` |
| 7 字幕封面尾帧 | `references/subtitle-cover.md` | `make_layers.py`、`make_cards.py` |
| 8 合成 | `references/assembly.md` | `assemble.py`（路线 A，ffmpeg）／`plan_to_hyperframes.py`（路线 B，HyperFrames） |
| 交剪映 | `references/jianying.md` | — |

## 三条最值钱的教训

1. **锚点压过文字描述** —— 用之前先量 R−B／饱和／题材。
   2026-12-15 那张 A 支线锚点 R−B +87.3、束发交领汉装厚涂，
   而任务是清代冷调工笔细线，四帧全漂。**先出风格基线帧。**
2. **否定要给物理证据** —— 不写「门不许敞开」，
   写「门闩横插进木托、闩头探出」。
3. **字幕必须是透明叠层** —— 不要用「题字图 − 原图」求差：
   JPEG 噪声会被抠进来（占全图 4.53%），白字压亮底又会把字本身卡掉。

## 成本

四帧绝句标准配 **11–14 积分，约 15 分钟**（含用户点击）。
字幕/封面/尾帧/环境声/合成全部 **0 积分**。
