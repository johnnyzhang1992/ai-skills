# poet-life-video · 诗人生平竖屏解说视频

把一位诗人做成 **1080×1920 竖屏解说视频**：一张图装 1–2 格、信息层三段式、
整段念白、按语音切点对齐、溶解＋推拉合成。

**内容不从零做**——直接吃 `poet-life-illustrations` 已产出的 `pages.yaml`
（生平查证、四格文案、每格的 `scene` 全在里头）。本技能解决的是**换介质**：
长图给人划着读（一屏 160 字），视频由旁白带着走，所以一页四格要裁成一到两镜。

产物不是"会动的明信片"（那是 `gushi-poem-illustration`），是**会动的信息图**。

## 什么时候用 / 什么时候别用

**用**：把**一位诗人的一生**做成 1080×1920 **竖屏解说视频**。
**别用**：只要静态长图（→ `poet-lifeline` 或 `poet-life-illustrations`）、
只要一首诗成片（→ `gushi-poem-video`，那个按句分镜、有环境声六层法）。

**骨架复用 `poet-life-illustrations` 的内容层**，只解决「长图换成视频该砍掉什么」。

**要即梦**（出图）＋ **重度依赖 ffmpeg**（叠化、ducking、响度、导出）。
排字字体是 **Kaiti**。环境声取本机 Final Cut Pro 音效库，0 成本。

## 装

```bash
git clone git@github.com:johnnyzhang1992/ai-skills.git
ln -sfn ~/ai-skills/poet-life-video ~/.workbuddy/skills/poet-life-video
cd ~/.workbuddy/skills/poet-life-video
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

需要 `ffmpeg`（合成那一步）。出图可走即梦 CLI 或千问/万相 HTTP API，二者都不必填。
可选：**Node 22.19+ 与 chrome-headless-shell**（路线 B HyperFrames 渲染）；不装也能走路线 A。

## 流程

```
pages.yaml ──plan_video──▶ storyboard.yaml ──出图──▶ sheets/
                                │                      │
                          make_narr / nianhao          │
                                ▼                      ▼
                          narr/*.mp3 ─align_shots─▶ info-layers/  ← stamp_info
                                └────────── build_video ─────────▶ 成片
```

| 步 | 命令 | 说明 |
|---|---|---|
| 1 分镜 | `plan_video pages.yaml --pick p1:1-4,p3:3` | 每页取哪几格、密度预算、写稿字数上限 |
| 2 复查 | `plan_video storyboard.yaml --check` | 自动识别输入是 pages 还是 storyboard |
| 3 纪年 | `nianhao --fill storyboard.yaml --birth 701` | 年号↔公元、虚岁、年内改元告警 |
| 4 出图 | 即梦画布节点，或 `wan_gen.py --ref 锚点.jpg -n 12 --sequential` | 9:16 出图 |
| 5 信息层 | `stamp_info storyboard.yaml` | 角标／右上竖排／底部卡片，产出透明叠层 |
| 6 念白 | `make_narr storyboard.yaml narr_full` | 整段一次生成（2 积分），带同音字替换 |
| 7 对齐 | `align_shots narr_085.mp3 --map narr_full.map.json` | silencedetect 段 → 镜，边界单调 DP |
| 8 合成 | `build_video ... --draft` | 草稿 22 秒；正式加 3× 上采样约 10 分钟。路线 B：`plan_to_hyperframes.py ... --render`（2 分钟，可 `hyperframes preview` 预览） |

## 三条硬规则

**① 密度预算 ≤4 单元**

```
卡片预算 = 格数 + 每条大事×1 + 每条作品×1 + 判词×2  ≤ 4
竖排预算 = 名句 ≤2 联（独立额度，不占卡片）
```

推论：**要放大事或名句，这张图最多 2 格**——3 格以上格子占满画面，只剩角标。

**② 样式全片固定，内容超了删字，不许缩字号**

常量集中在 `scripts/info_style.py`，封面卡片与正文卡片共用一套。
缩字号会让翻页时字忽大忽小——观众不会说"这行小了"，只会觉得片子糙。

**③ 信息层必须是独立透明叠层，不能烤进原图**

烤进去的话 `zoompan` 连字一起居中裁切：`out` 镜 z=1.10 时卡片下缘从 0.800 掉到 0.773。
分两层之后推拉照做、字不动。

## 文档

| 文件 | 看什么 |
|---|---|
| `SKILL.md` | 入口、流水线进度、硬规则 |
| `references/storyboard.md` | 格数选择、密度预算、信息层四类、写稿反推 |
| `references/image-style.md` | 9:16 下每格形状、出图三条、定妆分档、多格提示词组装法 |
| `references/subtitle.md` | **信息层样式规范**（角标／竖排／卡片七节，含豆腐块字符表） |
| `references/narration.md` | 语速分文体、整段生成与对齐、引诗三规则、多音字、电平 |
| `references/video-spec.md` | 时间轴数学、渲染提速（含路线 B HyperFrames）、wan 跑通记录、封面卡片参数 |
| `references/open-questions.md` | 已定与待定 |

## 出图通道

| 通道 | 用时 | 特点 |
|---|---|---|
| 即梦 `seedream_5.5` i2i | 15–20 s | 画法贴 A-1 水彩，需建画布节点，3–4 积分/张 |
| `wan2.7-image` 同步 API | 12–14 s | **不用轮询不用建节点**；`enable_sequential` 一次出 ≤12 张 |
| `wan2.7-image-pro` | 21 s | 亮度一次到位，支持 4K |
| `qwen-image-3.0-pro` | 64–68 s | 平涂细线，最像工笔淡彩 |

wan 系走 `scripts/wan_gen.py`，支持参考图（URL 或 base64，PNG 不能带 alpha）。
**按 token 计费**：纯文 2887，挂 1 张锚点组图 16676。

## 当前状态

链条已全线跑通并用李白片验证（`build/` 里有 89.58 秒 draft）。
**正式图未出**——13 个 9:16 节点在即梦画布上等生成。

已知待办见 `references/open-questions.md`。

## 不要

- 不自动发布，不自动提交 git。
- 中文一个字都不让模型写——信息层全部 PIL 排版。
- 不用影视、游戏、AI 图作史料；不把后人评语讲成本人事实。
- 系年有异说不坐实（如《静夜思》写作年份）。
