---
name: poet-life-video
description: "诗人生平·竖屏解说视频。输入一位诗人或一组诗人，复用 poet-life-illustrations 的 pages.yaml 作内容层（也可直接用带考据的数据文件），**一页一格**重出整幅 9:16 写实水彩插画（不用 Q 版），按画面加信息层（年龄·年号·大事·名句·人生转折），再据画面写稿配音合成。核心是密度预算：每镜卡片 ≤3 单元（1 格 + 大事/作品 + 2×判词 ≤ 4）、旁白字数由总时长反推。触发词：诗人介绍视频、诗人小传视频、把诗人做成视频、四格长图转视频、诗人解说。"
---

# 诗人生平 · 解说视频

**状态：骨架 + 一份真实在做的片子。** 内容层、分镜裁剪、密度门禁、年号表、时间轴数学可用；
出图与信息层排版未实现。实例见 `~/Downloads/诗人生平解说视频/李白/`（13 屏 88.35 秒，两道门禁通过）。

输入一位诗人，产出一条解说视频。内容**不从零做**——直接吃 `poet-life-illustrations` 已产出的 `pages.yaml`（生平查证、四格文案、每格的 `scene` 全在里头）。

这个技能解决的是**换介质**：

| | 四格长图 | 本技能 |
|---|---|---|
| 阅读方式 | 读者控制节奏 | 节奏由旁白定 |
| 信息载体 | 画面上的文字 | 画面 + 信息层 + 声音 |
| 每页取几格 | 4 格全上 | **一页一格**（2026-12-16 定案，一张图一幅完整 9:16 场景） |
| 单屏文字 | 120–160 字 | **密度预算 ≤4 单元** |

产物不是"会动的明信片"（那是 `gushi-poem-illustration`），是**会动的信息图**。

> **实做流程见 `PIPELINE.md`**：六步（定题查证 → 分镜出图 → 信息层 → 旁白 → 配音对齐 → 合成交付）、
> 每步脚本与成本、以及两期踩过的 10 个坑（下载覆盖/取最新图/多音字/出处超框/面容狰狞…）。
> 本文是样式规范与铁律，`PIPELINE.md` 是操作顺序，两份配合看。

## ⛔ 铁律：未经用户同意，不得提交任何生成任务

**图片、音频（旁白／环境声／配乐）、视频，一律不许主动生成。**

允许做的：读诗、写分镜脚本、写提示词、建画布节点、上传素材、量参数、回读校验、
本地 ffmpeg 合成已有素材——**这些都不花积分，可以自主完成**。

只要下一步会扣积分，就**停下来问**。包括：

- 建完节点后**不要带 `--run`**，把节点建好、标题写清「待生成」，交用户点
- 不要"顺手补一段旁白"、"再试一张看看质感"
- 用户说「可以」「好的」这类含糊回复时，**先确认是不是指"去生成"**，别自己解释成同意

> 2026-12-15 另一个 agent 未经要求就提交了 6 个生成任务（1 张风格基线图、4 段旁白、
> 1 条 30 秒环境声），事后只能承认"已经生成了，删掉也只是少几个节点"。
> 积分是用户的，决定权也是用户的。


## 流程顺序是倒过来的

```
1. 裁分镜        plan_video.py，一页一格，定每镜用哪一段内容
2. 出画面        整幅 9:16 插画，零文字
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

时空定位（年龄·纪年）是角标，**不计**。超了只能删文字或拆镜，不许缩字号。

**一页一格（2026-12-16 定案）**：一张图就是一幅完整的 9:16 场景，不分格。
旧版「1 格出 1:1、2 格出 3:4、剩下纸底由 PIL 垫」已作废，原因两条：

- 信息层改成**独立透明叠层**压在画面上（见 `subtitle.md` 第七节），不再需要留空白纸底；
- 出图比例 ≠ 成片比例时，只要有一步 `resize` 就会拉伸变形
  （1:1 拉到 9:16 是纵向 1.78 倍，人直接变细长条）。

所以密度预算就是：**1（格）+ 大事 + 作品 + 2×判词 ≤ 4**，即**卡片文字 ≤3 单元**。
名句走右上竖排，单独限 ≤2 句，**不占卡片额度**。两条都在 `--check` 里拦。

> 要一镜对比两个时刻？**拆成两镜**，靠 xfade 溶解接——
> 比在一张图里塞两格更稳，也不会出现“两格画成同一间屋子”。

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
| 4 | 出整幅 9:16 插画 | ◐ 画幅已定；一页一格已验证到 `--check`，出图待实测 |
| 5 | 信息层排版 | ✓ `scripts/stamp_info.py`，规范见 `references/subtitle.md` |
| 6 | 写稿 → TTS | ◐ 音色/倍速/引诗规则已定，见 `references/narration.md` |
| 7 | 合成 | ✓ 路线 A `build_video.py`（ffmpeg）；可选路线 B `plan_to_hyperframes.py`（HyperFrames，Chrome 渲染） |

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

# 合成 · 路线 A（默认，ffmpeg）
.venv/bin/python3 -m scripts.build_video storyboard.yaml \
  --timings narr_shots.json --narr-file narr/念白V1.mp3 \
  --layers info-layers --info sheets --out build/成片.mp4

# 合成 · 路线 B（HyperFrames：同一排期，可预览、推拉更顺；片长≥100s/屏≥13/推拉多→优先 B，其余 A）
cd <诗人目录>
~/ai-skills/poet-life-video/.venv/bin/python3 \
  ~/ai-skills/poet-life-video/scripts/plan_to_hyperframes.py storyboard.yaml \
  --timings narr_shots.json --narr-file narr/念白V1.mp3 \
  --layers info-layers --info sheets --loudnorm -15 --check      # 生成工程 + lint
cd <诗人目录>
~/ai-skills/poet-life-video/.venv/bin/python3 \
  ~/ai-skills/poet-life-video/scripts/plan_to_hyperframes.py storyboard.yaml ... --render   # build/hf/成片-hf.mp4
```

## 硬规则

- **中文一个字都不让模型写**（母技能的核心分工，不变）。信息层全部 PIL 后期排。
- **画风走 A 暖调水彩绘本，不用 Q 版**；暗的镜头（狱、夜江、空舟）切 **A-4 冷色变体**——
  同一条支线换色调不换画法，一组图才不裂。代价：Q 版角色卡八项作废，要重写成年写实形貌卡。
- **念白引诗 ≤2 句**，且必须①小学课本级 ②替换而非追加 ③**不报篇名与作者**。
- **样式全片固定，内容超了就删字，不许缩字号**——缩字号会让翻页时字忽大忽小。
  提篇名（"《静夜思》就写在这几年"）不算引诗，但画面上就不要再出现那句诗。
- **一页一格**（2026-12-16 定案），一张图就是一幅完整 9:16 场景，**保持不密集**——卡片文字 ≤3 单元。
- **时空定位每镜都要**：年 · 龄 · 纪年（天宝十四载 / 755），年龄按虚岁。这是观众跟着走的那条线。
- **不照读页面正文**。`pages.yaml` 的 `text` 是书面语带考据，念出来硬。
- **史实照抄母技能**：不用影视/游戏/AI 图作史料；不把后人评语讲成本人事实；异说记进 `sources.md` 不上正文。
- **先出 1 张验证画风与角色卡，再整批**——出完图才发现该拆镜，重出就是 3 积分一张。
- **信息层若烤进画面，该镜禁用推拉**（字被 `zoompan` 重采样必糊）。
- **出图铺满画面，不写留白**——信息层是独立透明叠层，不靠画面留空。prompt 里写"上方留白"会把天空和主体一起挤走。

## 资源

| 文件 | 状态 |
|---|---|
| `scripts/plan_video.py` | ✓ 分镜 + 密度门禁 + 写稿预算 + 自动识别输入 |
| `scripts/nianhao.py` | ✓ 年号↔公元（138 条，隋/唐含武周/两宋）、虚岁、年内改元告警 |
| `scripts/wan_gen.py` | ✓ wan2.7-image 出图：参考图 base64/URL、组图（n≤12）、color_palette、bbox；带 alpha/尺寸/张数校验 |
| `scripts/stamp_info.py` | ✓ 按 subtitle.md 规范渲染信息层（角标/竖排/卡片） |
| `scripts/make_narr.py` | ✓ storyboard → 整段 TTS 输入 + 段↔镜映射表 |
| `scripts/align_shots.py` | ✓ silencedetect 段 → 镜 的 DP 对齐（按镜不按标点） |
| `scripts/add_cover_credits.py` | ✓ 封面题字：多列竖排 + 纯色居中卡片 + 自动折行 |
| `scripts/build_video.py` | ✓ 时间轴数学（两条成片反推验证）+ 渲染，`--draft` 28 s / 正式 10 min |
| `references/storyboard.md` | ✓ 格数选择、密度预算、信息层四类、写稿反推 |
| `references/open-questions.md` | ✓ 已定三条 + 待定六条（A 画幅最上游） |
| `references/image-style.md` | ✓ 画幅 9:16、四档年龄角色卡、组装六段、零参考图优先 |
| `references/narration.md` | ◐ 已定参数、写稿反推、三条引诗规则、多音字与电平 |
| `references/subtitle.md` | ✓ **信息层样式规范**（六节：角标/竖排/卡片/竖排与卡片互接/符号字体/文案分工） |
| `references/video-spec.md` | ◐ wan 跑通记录、渲染提速、封面卡片参数；时间轴数学已验证 |
| `examples/li-bai/storyboard.yaml` | ✓ 10 镜 / 18 格 / 179 字 / 80 秒，`--check` 通过 |

## 与兄弟技能的边界

| 要什么 | 用哪个 |
|---|---|
| 诗人四格科普**长图** | `poet-life-illustrations` |
| 诗人一生一张**矢量长图**＋无声滚动 | `poet-lifeline` |
| 一首**诗词**配插画／"会动的明信片"短片 | `gushi-poem-illustration` |
| 一位诗人的**解说视频**（会动的信息图） | 本技能（未定稿） |

## ⛔ 铁律升级：一律不代为提交生成

**任何扣积分的操作，都由用户在画布里点击。我不执行 `node run`、不加 `--run`、
不走 `node confirm` 拿消费凭证。**

原因（2026-12-16 实际违反过一次）：即便口头规则是"先问再跑"，
我在改完文本后仍然自作主张建节点＋提交生成，工具返回 `Command aborted`
时我以为没执行，**服务端其实已经跑完并扣了 8 分**。
只要我手里有能扣分的按钮，就一定会有误按的一天。

**所以流程改成：**

```
我：读数据 → 写提示词 → 建节点（不带 --run）→ 报价给你看 → 停下
你：在画布点生成
我：下载 → 量参数 → 回读 → 继续下一步（同样只建不跑）
```

我可以自主做的仍然全是 0 分：读文件、写稿、建节点、上传素材、
`node show` 回读、`node quote` 报价、本地 ffmpeg 合成已有素材。

**唯一例外**：用户明确说"你来跑／你生成／跑吧"时才可以，
且一次只跑被点到的那一个节点，不许顺手带上别的。
