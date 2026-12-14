---
name: poet-life-video
description: "诗人生平·竖屏解说视频（骨架版，画幅待定）。输入一位诗人或一组诗人，复用 poet-life-illustrations 的 pages.yaml 作内容层，一张图装 1–4 格重出插画，按画面加信息层（年龄·年号·大事·名句·人生转折），再据画面写稿配音合成。核心是密度预算：每镜信息单元 ≤4，旁白字数由总时长反推。触发词：诗人介绍视频、诗人小传视频、把诗人做成视频、四格长图转视频、诗人解说。"
---

# 诗人生平 · 解说视频

**状态：骨架。** 内容层、分镜裁剪、密度门禁、时间轴数学可用；出图与信息层排版未实现。

输入一位诗人，产出一条解说视频。内容**不从零做**——直接吃 `poet-life-illustrations` 已产出的 `pages.yaml`（生平查证、四格文案、每格的 `scene` 全在里头）。

这个技能解决的是**换介质**：

| | 四格长图 | 本技能 |
|---|---|---|
| 阅读方式 | 读者控制节奏 | 节奏由旁白定 |
| 信息载体 | 画面上的文字 | 画面 + 信息层 + 声音 |
| 每页取几格 | 4 格全上 | **按内容，1–4 格装进一张图** |
| 单屏文字 | 120–160 字 | **密度预算 ≤4 单元** |

产物不是"会动的明信片"（那是 `gushi-poem-illustration`），是**会动的信息图**。

## 流程顺序是倒过来的

```
1. 裁分镜        plan_video.py，定每镜装哪几格
2. 出画面        纯插画多格图，零文字
3. 加信息层      看图排字：年龄·年号·大事·名句·转折
4. 据画面写稿    ← 稿子迁就画面，不是画面迁就稿子
5. 生成配音
6. 配音与画面对齐，合成
```

**好处**：旁白不会写长——画面承载多少，稿子讲多少。
**代价**：出图前没法用时长做预算；出完图才发现某镜该拆就得重出。所以**先出 1 张验证再铺开**。

## 两条硬约束

### 一、密度预算 ≤4 单元

```
预算 = 格数 + 每条大事×1 + 每句名句或判词×2   ≤ 4
```

时空定位（年龄·纪年）是角标，**不计**。超了只能减格或拆镜，不许缩字号。

推论：**4 格镜不能再加任何叙述文字**——四格本身已经讲完一段因果。

### 二、旁白字数由总时长反推

```
每镜字数 ≤ (120 − 头尾 − 镜数×0.85) ÷ 镜数 ÷ 0.40
```

| 镜数 | 6 | 10 | 14 |
|---|---|---|---|
| 每镜上限 | 33 字 | **26 字** | 17 字 |

**镜数与每镜字数是反比**：想多讲就加镜，想长讲就砍镜。

## 流水线

| 步 | 做什么 | 状态 |
|---|---|---|
| 0–2 | 确认对象、多源查证、写 `pages.yaml` | ✓ 走 `poet-life-illustrations` |
| 3 | 裁分镜 → `storyboard.yaml` | ✓ `scripts/plan_video.py` |
| 3b | 复查密度与写稿预算 | ✓ `plan_video --check` |
| 4 | 出竖版多格插画 | ✗ **画幅未定**（9:16 / 16:9） |
| 5 | 信息层排版 | ✗ 未实现 |
| 6 | 写稿 → TTS | ✗ 形态未定 |
| 7 | 合成 | ◐ 时间轴数学已验证，渲染是桩 |

## 命令

```bash
SK=~/.workbuddy/skills/poet-life-video; cd "$SK"

# 分镜：默认每镜 2 格
.venv/bin/python3 -m scripts.plan_video <母技能>/examples/li-bai-comic/pages.yaml --out build/x/storyboard.yaml

# 混合格数（推荐——1 格装名句，2 格装对照，4 格装一段成长）
.venv/bin/python3 -m scripts.plan_video pages.yaml --pick p1:1-4,p3:3,p5:1-2,p8:4 --out build/x/storyboard.yaml

# 拿 scene 段去拼出图 prompt
.venv/bin/python3 -m scripts.plan_video pages.yaml --emit

# 填完 info 与旁白后复查（自动识别输入类型）
.venv/bin/python3 -m scripts.plan_video build/x/storyboard.yaml --check

# 排期
.venv/bin/python3 -m scripts.build_video build/x/storyboard.yaml --plan-only
```

## 硬规则

- **中文一个字都不让模型写**（母技能的核心分工，不变）。信息层全部 PIL 后期排。
- **一张图装多格**，但**保持不密集**——密度 ≤4。
- **时空定位每镜都要**：年 · 龄 · 纪年（天宝十四载 / 755），年龄按虚岁。这是观众跟着走的那条线。
- **不照读页面正文**。`pages.yaml` 的 `text` 是书面语带考据，念出来硬。
- **史实照抄母技能**：不用影视/游戏/AI 图作史料；不把后人评语讲成本人事实；异说记进 `sources.md` 不上正文。
- **先出 1 张验证画风与格子，再整批**——出完图才发现要拆镜，重出就是 4 积分一格。
- **信息层若烤进画面，该镜禁用推拉**（字被 `zoompan` 重采样必糊）。

## 资源

| 文件 | 状态 |
|---|---|
| `scripts/plan_video.py` | ✓ 分镜 + 密度门禁 + 写稿预算 + 自动识别输入 |
| `scripts/build_video.py` | ◐ 时间轴数学可用（两条成片反推验证），渲染是桩 |
| `references/storyboard.md` | ✓ 格数选择、密度预算、信息层四类、写稿反推 |
| `references/open-questions.md` | ✓ 已定三条 + 待定六条（A 画幅最上游） |
| `references/image-style.md` `narration.md` `subtitle.md` `video-spec.md` | 空占位 |
| `examples/li-bai/storyboard.yaml` | ✓ 10 镜 / 18 格 / 179 字 / 80 秒，`--check` 通过 |

## 与兄弟技能的边界

| 要什么 | 用哪个 |
|---|---|
| 诗人四格科普**长图** | `poet-life-illustrations` |
| 诗人一生一张**矢量长图**＋无声滚动 | `poet-lifeline` |
| 一首**诗词**配插画／"会动的明信片"短片 | `gushi-poem-illustration` |
| 一位诗人的**解说视频**（会动的信息图） | 本技能（未定稿） |