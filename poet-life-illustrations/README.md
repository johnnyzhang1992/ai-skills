# poet-life-illustrations 诗人生平四格长图

输入一位诗人，或者一组诗人，产出竖版的科普长图：封面 + 若干页四格正文 + 可选的代表作清单页。成品 1080×1440，Q 版水彩人物演场景，标题、序号、正文、页码、姓名全部由脚本排版。

<img src="docs/preview.jpg" width="100%">

## 什么时候用 / 什么时候别用

**用**：把**一位或一组诗人的一生**做成**一页一页的四格科普漫画**（1080×1440 位图）。
**别用**：要可下滑的矢量长图（→ `poet-lifeline`）、要视频（→ `poet-life-video`）、
要给**一首诗**配意境图（→ `gushi-poem-illustration`，那个有叙述视角/物质链条那套校验）。

**要即梦**：插画由即梦出图，走「建节点 → 报预算 → 用户点生成」，**不自动跑**。
**不用 ffmpeg**：成品是位图，没有视频环节。

排字字体是 **Songti**，不是 Kaiti —— 别和诗词视频那两个串。

## 核心分工

**AI 只画插画，中文一个字都不让模型写。**

模型写汉字必错，而且错了不好改；排版文字由 PIL 画，随时可改。这条分工决定了成品能不能直接发，是这个技能和「让 AI 直接画一页图文」的根本区别。

## 装

```bash
git clone https://github.com/johnnyzhang1992/ai-skills.git
ln -sfn ~/ai-skills/poet-life-illustrations ~/.workbuddy/skills/poet-life-illustrations
pip install PyYAML Pillow
```

`github.com` 直连慢的话，用 SSH（`git@github.com:johnnyzhang1992/ai-skills.git`）或者下 zip 包。

装完对 Agent 说「给李白做一张四格科普长图」或「大历十才子，一人一页」，技能会被触发。

## 跑一遍

```bash
cd ~/.workbuddy/skills/poet-life-illustrations

# 文案门禁，不通过就不出图
python3 -m scripts.compose_comic examples/li-bai-comic/pages.yaml --check

# 单页合成（缺插画会自动画灰块，先用来看版式）
python3 -m scripts.compose_comic examples/li-bai-comic/pages.yaml --pages p1 --out /tmp/pli

# 全量 + 封面
python3 -m scripts.compose_comic examples/li-bai-comic/pages.yaml --cover
```

`--check` 退出码 0 表示文案过关。它会查每格正文超行、清单页帧数、缺失的 `scene`。

## 三种模式

| | `pages.yaml` 怎么写 | 适用 |
|---|---|---|
| 单人传 | 四格推进一个人的一生，末尾加清单页 | 李白、杜甫这类材料足的人 |
| 合册 | `meta.name` 写群体，各页可挂在同一个人物或不同人物上 | 初唐四杰、边塞三家 |
| 一人一页 | 每页加 `person`，页头出深蓝姓名胶囊 | 大历十才子这类「一行名字、十种下落」 |

材料薄的人出 3 页加封面就够，不必为凑 7 页灌水。

## 出图成本

两种模式，实测差三倍多：

| | 模式 A 单格 | 模式 B 拼版 |
|---|---|---|
| 每页出图 | 4 张 | **1 张 2×2 拼版** |
| 8 页正文 + 封面 | 33 张 | **9 张** |
| 整批画风翻车重出 | 32 张 | 8 张 |

模式 B 让模型在一张 1536×1024 里画四个等分场景，再用 `slice_sheet.py` 切成四格。十二套整本实测下来，除一套补过 1 格，其余零返工，没有一页串场。

## 目录

```
SKILL.md                  工作流、页数口径、硬规则、省 token 规范
TESTING.md                自包含冒烟测试，别的 agent 能照着跑
scripts/                  12 个模块：合成、切片、门禁、预算、接触表
references/               14 篇：漫画指南（含 40+ 条踩坑）、画风、肖像、字数预算、QC 清单
tests/                    123 个单元测试
examples/                 7 个已完成案例，含 pages.yaml 与 sources.md
```

## 已知限制

**批量合成会 SIGKILL（退出码 137）。** 一次 1–2 页，用多个独立进程串起来，别一把梭。

**字体按 macOS 配的。** 换系统要改常量，自己准备中文字体。

**生图后端要你选。** 内置 ImageGen 只适合试跑，成品默认走外部 API，读 `IMAGE_API_BASE`、`IMAGE_API_KEY`、`IMAGE_API_MODEL` 三个环境变量，契约见 `references/providers.md`。缺密钥会向你要，不猜、不打印。

**插画一致性靠文本。** 没有参考图时，同一角色跨页靠角色卡里的骨相与常服描述约束，上限就到这儿了。要更稳就走支持参考图的后端。

## 测试

```bash
pip install pytest
python3 -m pytest -q
```

应输出 123 passed。端到端那条会拿 `examples/su-shi/` 快照比对生成的 HTML 与 markdown，改过渲染逻辑后要一起更新快照。
