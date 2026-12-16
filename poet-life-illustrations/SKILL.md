---
name: poet-life-illustrations
description: "Use when the user asks for a Chinese poet's (or a group of poets') life as a 四格科普长图 / 漫画科普图解 / 公众号长图. Researches sources, writes pages.yaml, generates Q版水彩插画, and composes 1080×1440 pages plus a vertical cover; every Chinese character is typeset by PIL, never by the image model. Supports 单人传, 合册, 一人一页 (person name badge), and an optional 代表作清单 (2 or 3 columns). See TESTING.md for a self-contained smoke test that other agents can run."
---

# 诗人生平图记 · 四格科普长图

输入一位诗人或一组诗人，产出竖版科普长图：封面 + 若干页四格正文 + 可选代表作清单页。Q 版人物演场景，标题、序号、正文、页码、姓名全部由脚本排版。

**核心分工**：AI 只画插画，中文一个字都不让模型写。模型写中文必错，而排版文字随时可改——这是产品质量的分水岭。

## 何时使用

- 诗人、历史人物的科普长图、漫画图解、公众号长图。
- 16–40 格的信息密度，读者在手机上逐屏划。
- 需要史实、服饰、人物形象有据，但画风轻松。
- **单人传**：一位诗人，4–9 页正文按生平因果推进。
- **合册**：两人或多人共用一个名号（初唐四杰、吴中四士、郊寒岛瘦、张王乐府、大历十才子）。结构走「合论 → 分传 → 收束」，先查清这个称号是谁给的、距本人多少年、两人是否真有交游。
- **一人一页**：用户明确要求十人各一页这类，每页必须填 `person`，页头直接给出姓名胶囊。

需要写实水墨单幅、大幅面叙事图时，用文末「备选：写实组图」。

## 页数口径

默认含封面 ≤10 页，正文 4–9 页。**用户明确要求时按用户办**：大历十才子做了 10 页正文 + 封面 = 11 张，并省掉清单页避免拖到 12 张。清单页（`layout: works`）是**可选**的，不是每套必备；短套（6 页、7 页）、合册、一人一页都可省，名句分散到各页第三格。清单页支持 2 栏或 3 栏，复用正文页已出的 4 张图，不增加出图量。

页数由叙事定，不由出图成本定；每增一页 = 多 4 张插画，加页前先确认。

## 流水线

0. 确认对象（单人／合册／一人一页）、朝代、生卒口径、目标页数。
1. 多源查证：生卒、仕历、关键年份、代表诗作与名句，落 `sources.md`。**让掉的异说、笔记传闻、后人评语都要记进去**，正文只写能站住的。
2. 写 `pages.yaml`：每页 `kicker` + `title`（一人一页再加 `person`）→ 四格 `head` / `text` / `scene`；清单页写 `layout: works` 的 `frames` + `columns`。字段规则见 `references/comic-guide.md` 第二节。
3. 定**角色卡**：年龄、脸型、眉眼、须、衣、冠、鞋、随身物八项一次写全，逐格复用；年龄随页递增。合册每人一份，群像封面逐位给可对照的面部参数。
4. 文案门禁 `--check`；不过不出图。随后出一版**占位版式**（插画缺失自动画灰块）确认排版与文案。
5. **出插画走即梦画板，不自动生成**（规范见本文末「即梦出图规范」）。先按模式 B 整理每页 1 张 2×2 拼版提示词 → 复用或新建画布 → 写提示词与空图片占位节点 → **停下来报预算、等用户点生成**。用户点完通知后，才下载、`slice_sheet.py` 切四格、`fix_frames.py` 裁框。
6. 封面：单独用 **2:3 竖版**（1.5K）写提示词节点，用户点完后裁 `top 3:4` 去水印，存成 `panels/cover.png`，再 `--cover` 合成。脚本不裁水印。
7. 合成：正文页分批跑（一次 1–2 页），避免批量 SIGKILL；`--out` 指向新目录可重跑不覆盖交付稿。
8. 复核：`qc_grid` 拼接触表一次看整批；只重出不合格项。一人一页的套再把各页页头裁 300px 拼对比图，核姓名胶囊。
9. 归档：`pages.yaml` / `sources.md` 复制到 `examples/<slug>-comic/`，新坑补进 `references/comic-guide.md` 第十节。

文案门禁不通过不进入出图；占位版式没确认不批量出图。

## 出图模式（2026-11-09 实测新增）

> **出图一律走即梦 CLI + 画板提示词节点，不自动生成图片。**
> 完整规范见本文末「即梦出图规范」一节，**开工前必读**。

| | 模式 A 单格 | 模式 B 拼版 |
|---|---|---|
| 每页出图 | 4 张 | **1 张 2×2 拼版** |
| 8 页正文 + 封面 | 33 张 | **9 张（-73%）** |
| 10 页一人一页 + 封面 | 41 张 | **11 张** |
| 整批画风翻车重出 | 32 张 | 8 张 |

模式 B：一张 1536×1024 图里画精确 2×2 等分的四个独立场景 → `slice_sheet.py` 切成 `pN_1..4.png` → 合成器无感。切片会补右 7% / 下 9% 边缘来抵消 `_trim_watermark`，**不用改 `compose_comic.py`**。实测四格内容不串场、人物一致、纸面干净、画质在 485×298 显示区无可见损失。

**整本实测（2026-11-09～12，十二套）**：「一首压全场」返工 1 张、共 9 张；温庭筠 8 张；「晚唐写实一派」7 张；「边塞三家」5 张；「诗僧与白话诗」8 张；韦庄 8 张；崔颢 8 张；五人分册（郎士元 4、戴叔伦 6、顾况 6、刘长卿 7、李益 8）。除「一首压全场」补过 1 格，其余十一套零返工，**十二套全部 0 页串场、0 页回退 A**，模式 A 各需 13–29 张。相似场景一律先加地点标签与光线差异压一次；韦庄 28 格里 19 格是纯静物，靠「书斋案头／石窟洞口／驿馆廊下／刻书作坊／郊外杏林」也一次跑通。崔颢更进一步：`plan_images.py` 报「同页 3 格室内」时，把那一格 scene 从书斋案头改到庭院石案，预警就消了，**先改地点，别急着回退 A**。返工主要来自角色约束（妇人幼态），不是拼版本身。

**短套已验证**：正文裁到 3 页、清单页裁到「两栏各 6 条」都能跑通，`--check` 0 问题、封面正常、预算正常，**脚本不用改**。材料薄的人（如郎士元）就出 3 页 + 封面 4 张，别为凑 7 页灌水。

- 出图前跑 `plan_images.py` 拿预算与「左上/右上/左下/右下」场景段，它会标出高风险格和「同页 ≥3 格室内」的串场预警。
- **相似场景先别急着回退 A**：给每格加地点标签（「左上格（户外贡院外墙）」…）并写「四个地点与光线明显不同，绝对不要把四格画成同一间屋子」，多数能压住；仍串场再让那一页回退 A。两种模式可混用，合成器只认文件名。
- 某一格画砸时单独出 1 张模式 A 单格图覆盖 `pN_M.png`，别整页重出。**单格图必须先紧裁到 768×512 再调 `slice_sheet._pad_for_trim` 补边**，否则页面里这格明显偏空、人物偏小；步骤见 `references/image-budget.md` 第三节第 5 步。
- 拼版 prompt 必须落在几何分割上（「四个等大矩形、分割线在正中间」），**别写「四格科普漫画」**，坑表里记过这会额外长出小分镜；风格头里「画面是单幅完整场景，不要分镜」这句要改成「每个矩形内部各是一幅独立完整的场景，矩形内部不要再分镜」。
- 完整 SOP、prompt 模板、回退条件与成本对比见 `references/image-budget.md`。

## `pages.yaml` 要点

```yaml
meta:
  work: 漫画科普图解
  name: 大历十才子
  subtitle: 新唐书里的一行名字，十种下落
cover:
  tags: [一行十人, 宴集唱和, 五百篇与四首, 名单增删]
  scene: 竖版构图…
pages:
  - id: p8
    person: 耿湋        # 可选；一人一页必填 → 页头深蓝姓名胶囊
    kicker: 河东 · 括图书使   # 章节标签，写标题之外的第二层关键词
    title: 古道无人行，秋风动禾黍
    panels:
      - head: 左右拾遗
        text: 河东人，宝应二年进士，由盩厔县尉入朝任拾遗。左右拾遗，两书记得不一样。
        scene: 县衙堂前，一名青绿袍官员立在石阶上，门额完全空白
```

- `person` 与 `kicker`、页码排成 `[姓名] kicker ｜ 页码`；`--check` 会把胶囊宽度从标题余量里扣掉。字段缺省时旧套渲染不变。
- 每格正文 24–40 字，制作上压到 2 行；**`--check` 的硬门槛是 3 行**——正好 3 行只标「贴边」不报错，超过 3 行才退出码 1。小标题 4–6 字；页标题 ≤18 字。
- `text` 里的史实、引文逐字准确；`scene` 只写「谁·在哪·做什么·什么器物」，不写情绪形容词——形容词会被画成打光。
- 清单页（默认口径）：一句一首、不写评语、句末带「。」、名句 ≤16 字、篇名 ≤7 字，栏数 2 或 3，各栏条数取整（6/6/6 或 9/9），避免下半页空一大块。字数上限是制作约定；门禁只硬查「名句折行 >2、篇名超宽、栏数 2–4、帧数 2–5」。
- 清单页（`dense` 口径）：用户嫌「一句一首」太空、要求少列几首且句子完整时用 `dense: true`——每栏 3 首，绝句录全篇（`line` 用 `\n` 拆两行），字号放大、行高铺开到页底附近即可，**不要补收束说明段**，也别把 `sources.md` 之类内部文件名印到页脚；旧册不加此字段版式不变。详见 `references/comic-guide.md` 第八节。
- 一格一件事，四格一条因果线，不是四个知识点并列。

完整字段规则、prompt 模板、角色卡、验收清单与 40+ 条踩坑记录见 `references/comic-guide.md`。

## 命令

在技能根目录运行：

```bash
SK=/Users/johnnyzhang/.workbuddy/skills/poet-life-illustrations
cd "$SK"

# 文案门禁（不过不出图）
.venv/bin/python -m scripts.compose_comic build/<slug>/comic/pages.yaml --check

# 占位版式 / 单页合成 / 全量合成 / 封面
.venv/bin/python -m scripts.compose_comic build/<slug>/comic/pages.yaml --pages p1
.venv/bin/python -m scripts.compose_comic build/<slug>/comic/pages.yaml --pages p1,p2
.venv/bin/python -m scripts.compose_comic build/<slug>/comic/pages.yaml
.venv/bin/python -m scripts.compose_comic build/<slug>/comic/pages.yaml --cover

# 回归重跑：输出到新目录、插画指向已有 panels，不覆盖交付稿
.venv/bin/python -m scripts.compose_comic build/<slug>/comic/pages.yaml \
  --pages p8 --out /tmp/pli-real --panels build/<slug>/comic/panels

# 竖版封面先裁水印再合成（脚本不裁）
.venv/bin/python -c "from PIL import Image; im=Image.open('<竖版原图>').convert('RGB'); \
  im.crop((0,80,1024,1445)).save('build/<slug>/comic/panels/cover.png')"

# 接触表
.venv/bin/python -m scripts.qc_grid build/<slug>/comic/panels \
  --cols 4 --thumb 240 --out build/<slug>/comic/qc-grid.png

# 模式 B：出图预算 / 场景段 / 拼版切片
.venv/bin/python -m scripts.plan_images build/<slug>/comic/pages.yaml --emit /tmp/sheets.md
.venv/bin/python -m scripts.slice_sheet <拼版图.png> --page p8 --out build/<slug>/comic/panels
```

- `--check` 只查文案，退出码 1 表示有超行／超宽／缺 `scene`／清单页帧数不对。
- `--out` 改输出目录，`--panels` 改插画目录；两者都不给时默认在 `pages.yaml` 同级。
- 插画命名 `<page_id>_<序号>.png`（`p1_1.png` … `p10_4.png`），封面 `cover.png`。缺图自动画灰块，不报错。
- `qc_grid` 按「页号 → 格号」自然序排，`p10` 不会排在 `p2` 前，`cover.png` 自动排除。
- **批量会 SIGKILL（退出码 137）**：归档用单个 Python 进程一次复制，合成一次 1–2 页，用多个独立进程串起来。

## 硬规则

- 画布 1080×1440、3:4；正文出现 3 行就压短，宁可删字不改版面（脚本只在 >3 行时判失败）。
- 插画 1536×1024 横版、主体居中，右侧 10% 与底部 10% 留空——脚本裁右 7%、下 9% 去水印，压在下半部的主体会被切脚。
- 插画内零文字、零印章、零题跋、零匾额题字。纸面要空白，必须否定到笔画级：「不要有任何墨线、墨点、笔画、半个字、竖排假字，干净得像刚从柜子里取出来」；纯静物格还要删掉全部人物锚点，否则会自己长出书童。
- **稳定风格头**（一字不改）：`Q版三头身漫画插图，漫画式夸张：大脑袋、短身子、身高三头，人物身高只有三个头那么高，圆润的Q版身形，上身与腿都短，手脚圆润短小，墨线勾轮廓，线条干脆、平涂加水彩淡彩，米白纸底，青绿山水配色。画面是单幅完整场景，不要分镜、不要小格子、不要贴纸。绝不要写实人物肖像、不要写实水墨风、不要水墨晕染、不要唯美插画风、不要国画、不要工笔、不要四头身五头身、不要长腿、不要细长身形、不要幼儿脸。`
  别在 prompt 里提「四格」——会被理解成要画四个小分镜。别写「与四格科普漫画同一套画法」。
- 比例只写「三头身比例」＋上面那串实体锚点；写「头大身短、头占三分之一」会变 2 头身幼儿，写「骨相、颧骨」会翻成写实水墨。
- 成年男性必须有胡须（提到人物描述最前）；女性角色要写「已婚妇人、发髻全拢顶上、不要双丸髻、眼角细纹」并加成年男同框作参照；少年只写体格，不硬加胡子。
- 群像封面：人数是硬事实，用「十人并排一条横线 + 从左到右逐位点名」；同时先写关系约束「十张脸各不相同，不要复制粘贴同一张脸」，再逐位给可对照的脸型／眉／须／表情／头朝向。**不要放大裁切**（会切掉两端的人）。
- 服饰只换颜色与磨损度，不换形制；换形制等于换人。
- 字体缺失时先修 `compose_comic.py` 的 `FONT_*` 路径，不生成乱码。
- 重跑整套输出到新目录（`--out`），不覆盖已交付页面。
- 模式 B 的拼版 prompt 只写几何分割（「2 行 2 列四个等大矩形、分割线在正中间」），不要写「四格科普漫画」；同页 ≥3 格室内/案前会串场，按 `plan_images.py` 预警回退模式 A。

## 省 token 规范

成本烧在三处：逐格手写长 prompt、逐张读回原图、出完才发现文案溢出。按下面五条执行：

1. **prompt 是拼接，不是创作**。风格头与角色卡是常量，每格只换 `{动作}` 与 `{scene}`；模式 B 用 `plan_images.py --emit` 直接拿四段场景。
2. **先 `--check` 再出图**。文案超行是最高频返工源，一条命令提前拦掉。
3. **先占位版式，再出图**。灰块版式能确认分页、四格节奏、字数，此时改文案零成本。
4. **一页一批出图**（B 一页 1 张 / A 一页 4 张），中间不读图；整批出完拼接触表判断。先出 1 页验证画风再铺开。
5. **不逐张读原图**。接触表看整批；要判某一格时用 `--pages p1` 重合成那一页看效果。

## 测试与验收

**给其它 agent 的功能测试**：读 `TESTING.md`。那里有 T0–T9 共 10 条自包含用例（含拼版切片）、验收表模板、一段可直接复制给别的 agent 的测试提示词、故障速查表和当前基线状态。所有命令都不需要出图、不需要联网。

## 文档地图

| 文件 | 看什么 |
|---|---|
| `SKILL.md` | 入口、页数口径、流水线、硬规则（本文） |
| `TESTING.md` | 其它 agent 的冒烟测试与验收清单 |
| `references/comic-guide.md` | 字段规则、prompt 模板、角色卡、分页写法、第十节 40+ 条踩坑记录 |
| `references/image-budget.md` | 出图预算、模式 B 拼版 SOP、实测结论与回退条件 |
| `references/qc-checklist.md` | 逐项复核清单 |
| `examples/<slug>-comic/pages.yaml` | 37 套可直接跑 `--check` 的真实模板 |
| `build/<slug>/comic/` | 20 套带 `panels/` 的完整成稿，用于真实插画回归 |

## 输出

```text
build/<slug>/comic/
├── pages.yaml                  # N 页四格 + 可选 1 页 works
├── sources.md
├── panels/{cover.png,p1_1.png … pN_4.png}
├── 00_cover.png
├── 01_p1.png …               # 四格正文页（数量随页数变）
├── 09_p9.png                  # 可选：代表作清单
├── qc-grid.png                 # 插画接触表
└── headers-grid.png            # 可选：一人一页的页头对比图
```

## 备选：写实组图

需要大幅面写实水墨、单幅叙事图（封面 + 8–19 张 1080×1440）时，仍走原流水线：`timeline.yaml` → `validate_timeline` → `render_gates`（门禁 A/B）→ `render_prompts`（含 `prompts/compact/`）→ 出图 → `compose_cover` / `compose_article` / `compose_cards` → `qc_face_sheet`。要点是唯一面部锚点（三视图只出正面一张）、景别物理参照物、气质与用色分离。辅助命令：`status.py` 一屏看场次/年龄/景别/已出图，`peek.py` 出缩略图看单张。这条线的产物是长文配图，不是科普长图。

## 即梦出图规范（2026-12-11 起强制执行）

**出图只用即梦 CLI（`dreamina-canvas`），并且只写提示词、不点生成。** ImageGen 一类自动出图的路径停用。

### 一、模型与参数

| 项 | 取值 |
|---|---|
| 模型 | **`seedream_5.5`**（Seedream 5.5），别名 `5.5` |
| 分辨率 | **`1.5K`**（默认，不升 2K／3K，省积分） |
| 正文拼版 | `--ratio 3:2`，出 1872×1248，切片后每格 768×512 |
| 封面 | `--ratio 2:3`，出 1248×1872，裁 `(0,0,1024,1365)` 得 3:4 |
| `--count` | 留默认 1 |

- 单张 `quote.maxCredits` 一般 5 积分。**开工前必须按张数算总积分报给用户。**
- **出图张数口径（每次开工先算，不许超）**：正文页数 + 1 张封面。8 页正文 = **9 张**，7 页 = 8 张，6 页 = 7 张。清单页复用正文图，不额外出图。返工、补格另计，但要单独说明。
- **必须 2×2 四联拼版，不许改成一格一张**。理由：四格版式是等大的 2×2，拼版按中线对切正好得到四块等大图，与版式完全吻合，不缩放、比例一致；一格一张是 33 张，成本翻 3.7 倍。
- 拼版出问题（框线、白边、串场）时，**先改提示词或修 `fix_frames.py` 判据**，不轻易退回单格。只有某**一格**确实画砸才单独补 1 张，整页或整册退回模式 A 必须事先征得用户同意。
- `seedream_5.5` 的 `resolution` 只接受 1.5K／2K／3K，**没有 1K**，别传。
- 不支持的比例会被服务端静默改掉（例：`1:2` → `1:1`）。要竖版用 2:3，不要用 1:2；上下两格的 1:2 拼版在即梦上行不通。

### 二、画布复用规则

```bash
dreamina-canvas canvas ls --non-interactive --format table   # 先看有没有同名画布
dreamina-canvas canvas current                                # 看当前画布
dreamina-canvas canvas create "<诗人> · 四格科普长图"          # 没有同名才建，**不加 --use**
```

- 画布名固定为 `<诗人> · 四格科普长图`。已有同名画布就复用，不新建。
- 建画布**不要加 `--use`**，免得把用户当前在用的画布切走；后续所有写操作显式传 `--project-id`。
- 同一套的节点都在同一画布内，按页纵向排布：`p1` 到 `pN` 依次 `--x 0 --y 0/360/720/...`，封面 `--x 560 --y 0`。

### 三、写提示词与空占位（核心动作）

```bash
dreamina-canvas node create image \
  --mode t2i --model seedream_5.5 --ratio 3:2 --resolution 1.5K \
  --prompt "<整段提示词>" --title "林逋 p1 拼版" \
  --x 0 --y 0 --project-id <PID> --non-interactive --format json
```

- **不带 `--run`**，节点状态就是 `empty`，一分积分都不扣。这是唯一正确的写法。
- 写完用 `dreamina-canvas node ls --project-id <PID> --format table` 核对：节点数应等于「正文页数 + 1 封面」，状态全为 `empty`。
- 提示词太长、shell 引号易出错时，先把提示词写成 `build/<slug>/comic/prompts_sheet/pN.txt`，再用 `--prompt "$(cat 文件)"`。

### 四、审批闸门（硬规则）

**写完节点必须停下来报告，不许顺手 `--run`。**

报告内容固定四项：
1. 画布链接（`webUrl`）
2. 节点清单：每页一行，标明比例、分辨率、对应内容
3. **预算**：张数 × 5 积分 = 总额
4. 建议的点击顺序

- **超过 2 张图一律先报审批**；用户没明确批准，不得调用任何带 `--run` 的命令。
- 用户说「生成」才算批准。**「先做吧」「开始」不等于批准出图**，除非他明确说了「生成」「出图」「点吧」。
- 用户手动点生成后，会主动通知。**在此之前不要反复查节点状态、不要催。**
- 用户通知完成后：`node ls --status success` → `resource download` → 切片 → 裁框 → 合成。

### 五、出图后的收口

```bash
dreamina-canvas node ls --project-id <PID> --status success --format table
dreamina-canvas resource download <resource-id> -o build/<slug>/comic/raw/p1.png --non-interactive
.venv/bin/python -m scripts.slice_sheet build/<slug>/comic/raw/p1.png --page p1 --out build/<slug>/comic/panels
.venv/bin/python scripts/fix_frames.py build/<slug>/comic/panels/p1_*.png
```

- `slice_sheet.py` 会抹平台水印并补边；`fix_frames.py` 有「暗线框」与「内容边界」两套判据，浅色画面靠后者兜底（见 `references/comic-guide.md` 第十节）。
- 单格重出（只补 `pN_M.png`）时，即梦出的是完整 3:2 图，需 `resize((768,512))` → `_pad_for_trim` 补边，与切片格几何一致。

## 不要

- 不自动发布公众号，不自动提交 git。
- **不自动生成图片**：只写提示词节点并停在审批，见「即梦出图规范」第四节。
- 不把密钥写进仓库或输出。
- 不用影视、游戏、AI 图作史料；不把后人评语讲成本人事实。
- 不为凑格数编造事件或拆碎同一件事。
- 不让模型在画面里写字——包括「诗圣」「长安」这类两个字都不行。
