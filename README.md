# ai-skills

个人在用的 Agent 技能，可以直接装进 WorkBuddy / Claude Code 这类支持 SKILL.md 的客户端。

每个技能一个目录，含 `SKILL.md`（元信息与工作流）、`references/`（细则）、`scripts/`（可执行脚本）、`examples/`（能跑的示例）。

## 技能

六个技能，**先按对象分两家，再按产物分形态**：

| | 讲**一个人**（诗人平生） | 讲**一首诗**（单篇作品） |
|---|---|---|
| **静态图** | `poet-lifeline`、`poet-life-illustrations` | `gushi-poem-illustration` |
| **视频** | `poet-life-video` | `gushi-poem-video` |
| **音频** | `poet-podcast` | — |

### 逐个说清

| 技能 | 做什么 | 产出 | 要即梦？ | 要 ffmpeg？ | 排字字体 |
|---|---|---|---|---|---|
| [poet-lifeline](poet-lifeline/) | 把一位诗人的一生做成**一张可下滑的长图** | HTML → 全矢量 SVG/PNG，字随图缩放，能内联公众号 | **不用** | 要（导出/录屏） | Songti + PingFang |
| [poet-life-illustrations](poet-life-illustrations/) | 把一位/一组诗人做成**一页一页的四格科普漫画** | 1080×1440 位图（插画模型画，文字 PIL 排） | **要**（出插画） | **不用** | **Songti** |
| [poet-life-video](poet-life-video/) | 把一位诗人做成**竖屏解说视频** | 1080×1920，一图 1–2 格，信息层三段式 | **要**（出图） | **重度** | **Kaiti** |
| [gushi-poem-illustration](gushi-poem-illustration/) | 给**一首诗**配 4–8 帧成套插画 | 静态图组（四套画风按诗意选） | **要**（出图） | 要（抽帧/成片） | **Kaiti** |
| [gushi-poem-video](gushi-poem-video/) | 把**一首诗**做成竖屏成片 | 1080×1920，20–30s，含旁白/字幕/封面/尾帧 | **要**（图 + i2v + 旁白） | **重度** | **Kaiti** |
| [poet-podcast](poet-podcast/) | 把一位诗人做成**一期播客** | 稿件 + 念白音频 + 1400×1400 封面 | **要**（出念白/封面底图） | 要（量音频） | **Songti SC Black** |

### 两条容易搞混的线

**① 字体有两个阵营，不要跨阵营抄参数。**

- **宋体**：`poet-lifeline`、`poet-life-illustrations`、`poet-podcast` —— 排版/图文类
- **楷体**：`poet-life-video`、`gushi-poem-illustration`、`gushi-poem-video` —— 古风向影像类

（2026-12-17 实际踩过：在 `gushi-poem-video` 里做封面，抄了 `poet-podcast` 的
 Songti，造成「封面宋体、尾帧楷体」的割裂。）

**② 名字里都有 illustration 的两个，不是一回事。**

- `poet-life-illustrations`（复数）= 给**人**画**四格漫画**，有 `pages.yaml` 叙事约束
- `gushi-poem-illustration`（单数）= 给**诗**画**意境配图**，有叙述视角/物质链条/空间动线那套校验

### 共同铁律

**凡是要扣即梦积分的操作，一律由用户在画布里点。** 技能只建节点（不带 `--run`）、
报价、停下。旁白、图片、i2v 视频都一样——含糊的「可以」「好的」不算同意。

### 依赖

| | 必需 |
|---|---|
| 系统 | `ffmpeg`（除 `poet-life-illustrations` 外都要）、`dreamina-canvas` CLI（除 `poet-lifeline` 外都要）；可选 Node 22.19+ ＋ chrome-headless-shell（`gushi-poem-video` 路线 B：HyperFrames 渲染，可不装） |
| Python | Pillow、PyYAML；`poet-lifeline` 额外要 **playwright**（装完跑 `python3 -m playwright install chromium`） |
| 字体 | macOS 自带：`Songti.ttc`、`Kaiti.ttc`（在 AssetsV2 里，index 3 = Kaiti SC Bold） |
| 音效 | `poet-life-video` / `gushi-poem-video` 的环境声取本机 **Final Cut Pro 音效库**（0 成本） |

> 只有 `poet-life-video` 自带 `.venv`，其他技能的脚本目前都借用它跑。
> 这是历史遗留，不是设计——单独装某个技能时请自己建 venv。

| 技能 | 来源 |
|---|---|
| `poet-lifeline` | 改造自 [z-life-trajectory](https://github.com/tjxj/z-skills) |
| 其余五个 | 自研 |

### 它们怎么配合

- **`poet-life-video` 是骨架，内容层复用 `poet-life-illustrations`** ——
  它只解决「一张长图换成视频该砍掉什么」，不重建叙事方法。
- **`gushi-poem-video` 接在 `gushi-poem-illustration` 后面** ——
  前者管「图 → 成片」（音频选型、字幕架构、封面尾帧、合成），
  后者管「诗 → 图」（画风判断、叙述视角、出图纪律）。
  两个技能的 SKILL.md 互相指认对方为姊妹技能。
- **`poet-podcast` 产出的是音频**，与上面四个都不重叠；
  但它的封面用 **Songti SC Black**，与诗词视频那两个的 Kaiti 不同，别串。

## 装

```bash
git clone git@github.com:johnnyzhang1992/ai-skills.git

# 用软链，不要用 cp -r！
for s in poet-lifeline poet-life-illustrations gushi-poem-illustration \
         gushi-poem-video poet-life-video poet-podcast; do
  ln -sfn ~/ai-skills/$s ~/.workbuddy/skills/$s
done
pip install PyYAML Pillow
```

### 即梦积分（先领，不然跑不动）

本仓库八个技能里，除 `poet-lifeline` 外**全部靠即梦出图、出视频、出配音，每一步都扣积分**。
这也正是所有技能共同铁律「未经用户同意不得提交生成」的由来——
扣的是真金白银，决定权得在掏钱的人手里。

> 🎁 **即梦新人礼**：用我的邀请码注册立领 **100 积分**，SOTA 模型免费体验。
> 点 👉 <https://m.jimeng.jianying.com/s/fODap-ezf8U/> 或使用邀请码 **`MT44YJ`**，
> 打开【即梦】Web 马上创作。

100 积分够做什么（按各技能 `SKILL.md` 里的实测单价）：

| 项 | 积分 | 100 分 ≈ |
|---|---|---|
| 一张静态图（Seedream 5.0 Flash·1.5K，默认档） | 3 | 33 张 |
| 风格基线帧 | 3 | — |
| 一首四句绝句的**完整竖屏成片** | 约 10–12 | **8 期左右** |
| 一段旁白（`seedtts3` / `legacy_tts`） | 2 | 50 段 |
| 环境声（本机 Final Cut Pro 音效库） | **0** | 随便铺 |
| 字幕 / 封面 / 尾帧 / ffmpeg 合成 | **0** | 全是本地 PIL 与 ffmpeg |
| **i2v 真视频** | **6 / 秒** | 一段 6 秒就吃掉 36 分 |
| 旁白若换 `seed_audio_v1` + `text-reading` | 12 | 比默认贵 **6 倍** |

⚠ **别默认全片上 i2v**：一段 6 秒 = 36 积分 = 12 张静态图，五帧全上就是 180 分，
比整条静态流水线贵七倍。只给「不动就不成立」的那一帧上（风雪横扫、灯焰歪斜、涉水溅花），
其余用 ffmpeg 推拉（0 分）——**混合是常态，不是妥协**。

⚠ **别为了「留余量」上 2K/3K**：一张图最终只用在 60–400 px 的缩略图上，
多花钱、文件 5 MB、还慢。要更高分辨率就降采样，别升生成档位。

### ⚠ 正本只有一个：这个 git 仓库

三层目录的关系是：

```
~/.agents/skills/X   →   ~/.workbuddy/skills/X   →   ~/ai-skills/X（实体，唯一正本）
   agent 加载器读这里        WorkBuddy 的库            改动都提交到这里
```

**绝不要在 `~/.workbuddy/skills/` 或 `~/.agents/skills/` 里直接改技能文件。**
用 `cp -r` 部署会造出独立副本，两边各改各的，迟早分叉——
本仓库就因此丢过三周的 `poet-life-illustrations` 内容
（「即梦出图规范」整节 + 73 套案例只活在 `.workbuddy` 那份里，没进过版本控制）。

**怎么判断有没有分叉：**

```bash
for n in ~/ai-skills/*/; do
  m=$(basename "$n")
  [ -L ~/.workbuddy/skills/$m ] && continue        # 软链=单一来源，安全
  diff -rq "$n" ~/.workbuddy/skills/$m \
    --exclude=.git --exclude=.venv --exclude=build \
    --exclude=__pycache__ --exclude=.DS_Store >/dev/null 2>&1 \
    || echo "⚠ $m 是两份实体，已分叉"
done
```

**唯一不能转软链的：`poet-life-illustrations`** —— 它的 `.workbuddy` 副本里有约 3 GB
`build/` 生成产物（`.gitignore` 挡着，不进 git），转软链会让这批产物从路径上消失。
它靠仓库里的 `poet-life-illustrations/sync-workbuddy.sh` 对齐，**方向固定 git → workbuddy**：

```bash
~/ai-skills/poet-life-illustrations/sync-workbuddy.sh --check   # 看差异
~/ai-skills/poet-life-illustrations/sync-workbuddy.sh           # git → workbuddy
```

`github.com` 直连慢的话，用 SSH（`git@github.com:johnnyzhang1992/ai-skills.git`）或者下 zip 包。

装完直接对 Agent 说「做一张李白足迹长图」「给李白做一张四格科普长图」「把李白做成一条介绍视频」，或「给这首诗配图」「这首诗该用什么画风」。各技能的具体用法、依赖与限制见各自目录下的 README。

## 来源与致谢

这些技能不都是从零写的。

**poet-lifeline 是在 [tjxj/z-skills](https://github.com/tjxj/z-skills) 的 `z-life-trajectory` 基础上改造的**：排版引擎、22 种基础内容块、50 个图标、公众号兼容检查、逐屏截图与录屏脚本都来自原项目。我做的是诗人方向的扩展（作品系年块、年表块）、几处卡片排版修正，以及把长图送进公众号的具体路径。

原项目作者：[tjxj](https://github.com/tjxj)，原仓库：https://github.com/tjxj/z-skills

**poet-life-illustrations 是自己从零写的**，没有上游依赖。它参考的是自己做过的几十套诗人四格长图里踩出来的经验，那些记录都留在 `references/comic-guide.md` 的坑表里。

**gushi-poem-illustration 也是自己写的**，没有上游代码。方法来自一百多张配图的实际返工：凡是画错的都记成一条规矩，比如鸟离人太近会被惊跑、人坐在树下枝上不会停鸟、只写「少年」模型会画个姑娘、写「绿阴幽草胜花时」不能把花画满。同题材的思考参考过两篇论文：Poetry2Image（哈工大，迭代校正）与 PoeticVis（情感/意象/修辞三层理解 + 图文一致性评分），但只借了它们的组织方式，没有用它们的代码与训练流程。

原仓库目前没有 LICENSE 文件（GitHub 接口返回的 license 为 null），版权默认归原作者。本仓库对这些改造内容仅作个人使用与分享，**如果你要把它用于商业分发，请先联系原作者取得许可**；也欢迎把这些改动提成 PR 回原仓库。
