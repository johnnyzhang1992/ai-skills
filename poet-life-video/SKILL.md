---
name: poet-life-video
description: "诗人生平·竖屏解说视频（骨架版，未定稿）。输入一位诗人或一组诗人，复用 poet-life-illustrations 的 pages.yaml 作为内容层，产出 1080×1920 竖屏解说视频。当前只定了内容层与分镜裁剪（plan_video.py），出图、字幕、配音三块是开放问题，见 references/open-questions.md。触发词：诗人介绍视频、诗人小传视频、把诗人做成视频、四格长图转视频。"
---

# 诗人生平 · 竖屏解说视频

**状态：骨架。** 内容层与分镜裁剪能跑；表现层（画面、字幕、配音）尚未定稿，不要拿去出正式片。

## 这个技能解决什么

`poet-life-illustrations` 产的是**给人划着读**的四格长图：一页 4 格、每格 24–40 字，信息密度按"读者会停下来看 10 秒"设计。

直接把它录成视频（`poet-lifeline/scripts/record.py` 那种滚动）会得到一个**没人看得完**的东西——一屏 160 字，停留 3 秒，等于没写。

所以这个技能不是"长图转视频"，是**换一种叙事介质**：

| | 四格长图 | 本技能 |
|---|---|---|
| 阅读方式 | 读者控制节奏 | 节奏由旁白定 |
| 信息载体 | 画面上的文字 | **声音** |
| 单屏文字量 | 120–160 字 | 待定 |
| 每页取几格 | 4 格全上 | **挑 1–2 格** |
| 画幅 | 1080×1440（3:4） | 1080×1920（9:16） |
| 总时长 | 不限 | 35–120 秒 |

**内容层完全复用**：多源查证、`sources.md`、`pages.yaml`、角色卡、史实门禁，都在母技能里做。本技能从 `pages.yaml` 起步。

## 流水线（当前进度）

| 步 | 做什么 | 状态 |
|---|---|---|
| 0 | 确认对象、朝代、生卒口径 —— 走母技能 | ✓ 复用 |
| 1 | 多源查证 → `sources.md` —— 走母技能 | ✓ 复用 |
| 2 | 写 `pages.yaml` —— 走母技能 | ✓ 复用 |
| 3 | **裁成分镜** `storyboard.yaml` | ✓ `scripts/plan_video.py` |
| 4 | 出竖版插画 | ✗ **待梳理** |
| 5 | 写旁白 → TTS | ✗ **待梳理** |
| 6 | 字幕与排版 | ✗ **待梳理** |
| 7 | 合成成片 | ◐ `scripts/build_video.py` 桩，未实现 |
| 8 | 复核与封面 | ✗ 待定 |

## 第 3 步：分镜裁剪（已实现）

```bash
SK=~/.workbuddy/skills/poet-life-video
cd "$SK"

python3 -m scripts.plan_video <母技能>/build/<slug>/comic/pages.yaml          # 自动挑，每页 1 镜
python3 -m scripts.plan_video pages.yaml --per-page 2                          # 每页 2 镜
python3 -m scripts.plan_video pages.yaml --pick p1:4,p2:2,p5:1                 # 手工指定
python3 -m scripts.plan_video pages.yaml --emit                                # 只打 scene 段
python3 -m scripts.plan_video pages.yaml --check                               # 只跑门禁
```

自动挑格按三个信号打分：与页标题的字面重合、有没有人物、scene 的信息量。挑完**必须人工过一遍**——脚本不懂哪一格是这一页的落点。

门禁查的是视频这一路的约束：镜数 5–14、单镜旁白 ≤44 字、字幕 ≤2 行 ×16 字、缺 scene、纯静物格预警。

规则与打分依据见 `references/storyboard.md`。

## 三处待梳理

**在动下一步之前先把这三块想清楚**，否则会把母技能的做法错搬过来。详见 `references/open-questions.md`。

1. **画面**——竖版插画从哪来？复用长图的横版切片（省钱、比例不合），还是每镜重出一张 9:16（4 积分/张、镜数×4）？画风要不要还是 Q 版三头身？
2. **字幕**——旁白是主要信息通道，字幕要不要跟念白逐字一致？长句怎么断？位置在底部还是像诗词那样竖排？
3. **配音**——诗人小传是**讲一个人的一生**，跟念一首诗完全不是一回事。语速、音色、要不要有"讲述者"的口气、要不要引诗句（引了就得处理多音字与文言白话混读）——都还没定。

## 硬规则（已定的几条）

- **不照读页面正文**。`plan_video.py` 生成的 `narration` 是**草稿**，是书面语，念出来硬，必须改写成口语。
- **一屏一句**。镜数 = 旁白句数，别一张图罩两三句（母技能踩过，见 gushi 的 video-assembly）。
- **画面带字就不许推拉**。字烤进图里再交给 `zoompan` 等于对文字重采样，笔画发虚。
- **史实照抄母技能**：不用影视、游戏、AI 图作史料；不把后人评语讲成本人事实；让掉的异说记进 `sources.md` 不上正文。
- **中文一个字都不让模型写**（母技能的核心分工，这条不变）。

## 资源

| 文件 | 状态 |
|---|---|
| `scripts/plan_video.py` | ✓ 可用 |
| `scripts/build_video.py` | ✗ 桩，等三块定完再写 |
| `references/storyboard.md` | ✓ 分镜裁剪规则 |
| `references/open-questions.md` | ✓ 三处待梳理的问题清单 |
| `references/image-style.md` | 空 |
| `references/narration.md` | 空 |
| `references/subtitle.md` | 空 |
| `references/video-spec.md` | 空 |

## 与兄弟技能的边界

| 要什么 | 用哪个 |
|---|---|
| 诗人四格科普**长图**（公众号划着看） | `poet-life-illustrations` |
| 诗人一生一张**矢量长图**＋无声滚动视频 | `poet-lifeline` |
| 一首**诗词**配成套插画／短片 | `gushi-poem-illustration` |
| 一位诗人的**竖屏解说视频** | 本技能（未定稿） |