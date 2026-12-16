# ai-skills

个人在用的 Agent 技能，可以直接装进 WorkBuddy / Claude Code 这类支持 SKILL.md 的客户端。

每个技能一个目录，含 `SKILL.md`（元信息与工作流）、`references/`（细则）、`scripts/`（可执行脚本）、`examples/`（能跑的示例）。

## 技能

| 技能 | 做什么 | 来源 |
|---|---|---|
| [poet-lifeline](poet-lifeline/) | 把一位诗人的一生做成超长动态 SVG + 竖屏视频，每屏带作品系年 | 改造自 [z-life-trajectory](https://github.com/tjxj/z-skills) |
| [poet-life-illustrations](poet-life-illustrations/) | 把一位或一组诗人做成分页的四格科普长图（1080×1440），Q 版水彩插画，中文全部由脚本排版 | 自研 |
| [gushi-poem-illustration](gushi-poem-illustration/) | 给一首诗词配成套插画：按诗意选画风、写分镜脚本待确认、人物跨帧不变 | 自研 |
| [poet-life-video](poet-life-video/) | 把一位诗人做成 1080×1920 竖屏解说视频：一张图装 1–2 格、信息层三段式（角标／右上竖排名句／底部叙述卡片）、整段念白按语音切点对齐 | 自研 |

前三个做的东西不一样；`poet-life-video` 是骨架，内容层复用 `poet-life-illustrations`，只解决“长图换成视频该砍掉什么”。`poet-lifeline` 是一张长图往下滑，全矢量、字随图缩放、能内联进公众号；`poet-life-illustrations` 是一页一页的四格漫画，插画由模型画、文字由 PIL 排，成品是位图；`gushi-poem-illustration` 是一首诗配四到八帧成套插画，四套画风按诗意选，一组图连成一条路。

前两个讲的是「怎么把一个人的一生排成图」，第三个讲的是「怎么把一首诗读对再画」。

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
