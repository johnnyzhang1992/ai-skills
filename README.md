# ai-skills

个人在用的 Agent 技能，可以直接装进 WorkBuddy / Claude Code 这类支持 SKILL.md 的客户端。

每个技能一个目录，含 `SKILL.md`（元信息与工作流）、`references/`（细则）、`scripts/`（可执行脚本）、`examples/`（能跑的示例）。

## 技能

| 技能 | 做什么 | 来源 |
|---|---|---|
| [poet-lifeline](poet-lifeline/) | 把一位诗人的一生做成超长动态 SVG + 竖屏视频，每屏带作品系年 | 改造自 [z-life-trajectory](https://github.com/tjxj/z-skills) |
| [poet-life-illustrations](poet-life-illustrations/) | 把一位或一组诗人做成分页的四格科普长图（1080×1440），Q 版水彩插画，中文全部由脚本排版 | 自研 |

两者做的东西不一样：`poet-lifeline` 是一张长图往下滑，全矢量、字随图缩放、能内联进公众号；`poet-life-illustrations` 是一页一页的四格漫画，插画由模型画、文字由 PIL 排，成品是位图。

## 装

```bash
git clone https://github.com/johnnyzhang1992/ai-skills.git
cp -r ai-skills/poet-lifeline ai-skills/poet-life-illustrations ~/.workbuddy/skills/
pip install PyYAML Pillow
```

`github.com` 直连慢的话，用 SSH（`git@github.com:johnnyzhang1992/ai-skills.git`）或者下 zip 包。

装完直接对 Agent 说「做一张李白足迹长图」或「给李白做一张四格科普长图」。各技能的具体用法、依赖与限制见各自目录下的 README。

## 来源与致谢

这些技能不都是从零写的。

**poet-lifeline 是在 [tjxj/z-skills](https://github.com/tjxj/z-skills) 的 `z-life-trajectory` 基础上改造的**：排版引擎、22 种基础内容块、50 个图标、公众号兼容检查、逐屏截图与录屏脚本都来自原项目。我做的是诗人方向的扩展（作品系年块、年表块）、几处卡片排版修正，以及把长图送进公众号的具体路径。

原项目作者：[tjxj](https://github.com/tjxj)，原仓库：https://github.com/tjxj/z-skills

**poet-life-illustrations 是自己从零写的**，没有上游依赖。它参考的是自己做过的几十套诗人四格长图里踩出来的经验，那些记录都留在 `references/comic-guide.md` 的坑表里。

原仓库目前没有 LICENSE 文件（GitHub 接口返回的 license 为 null），版权默认归原作者。本仓库对这些改造内容仅作个人使用与分享，**如果你要把它用于商业分发，请先联系原作者取得许可**；也欢迎把这些改动提成 PR 回原仓库。
