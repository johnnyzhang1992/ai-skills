# poet-lifeline 诗人足迹长图

把一位诗人的一生做成一张超长的动态 SVG：封面是「足迹线路图」，一条主线从出生地走到终老之地，往下每屏讲一个时期，配这一阶段写下的作品（篇名、系年、名句）。每屏 750×1000（3:4），可以直接粘进公众号；也能录成 1080×1440 的竖屏视频。

<img src="docs/preview.jpg" width="100%">

## 什么时候用 / 什么时候别用

**用**：要一张**能往下滑的长图**，全矢量、字随图缩放、可直接内联公众号。
**别用**：要分页四格漫画（→ `poet-life-illustrations`）、要竖屏视频（→ `poet-life-video`）、
要给**一首诗**配图（→ `gushi-poem-illustration`）。

**不需要即梦** —— 六个技能里只有它完全不碰即梦：图是 HTML/SVG 渲染出来的，
靠 **playwright** 截图，不生成插画。要 `ffmpeg` 只做导出/录屏。

## 来源

本技能基于 **[z-life-trajectory](https://github.com/tjxj/z-skills)** 改造，原作者 [tjxj](https://github.com/tjxj/z-skills)，原仓库地址 https://github.com/tjxj/z-skills 。原技能做的是通用人物生平长图（企业家、运动员等），排版引擎、22 种内容块、图标库、公众号兼容检查、录屏脚本都来自原项目，这部分功劳不是我的。

本版做的是「诗人化」改造：新增作品系年块和年表块，修了几处卡片排版问题，补上把长图真正送进公众号的两条路。改动清单见下文。

## 装

```bash
git clone https://github.com/johnnyzhang1992/ai-skills.git
ln -sfn ~/ai-skills/poet-lifeline ~/.workbuddy/skills/poet-lifeline
```

出图只要 Python 3，标准库够用，不必装依赖。想把逐屏截图、录视频也用起来，`pip install -r requirements.txt`；Homebrew 的 Python 遇到 externally-managed 报错时加 `--break-system-packages`，或者换一个虚拟环境。

`github.com` 直连慢的话，用 SSH（`git@github.com:johnnyzhang1992/ai-skills.git`）或者下 zip 包，效果一样。

装完对 Agent 说「做一张李白足迹长图」或「杜甫的诗人年谱」，技能会被触发。

## 跑一遍

```bash
cd ~/.workbuddy/skills/poet-lifeline
python3 scripts/lifeline.py build examples/li-bai-poet.json -o libai.svg --strict
python3 scripts/lifeline.py lint libai.svg
python3 scripts/copy_page.py libai.svg -o libai-copy.html
```

`--strict` 应输出「14 屏（750x14000）68KB 77 个动画」，没有任何 `[提醒]`；`lint` 打勾。然后起本地服务打开复制页，点按钮、粘进公众号编辑器：

```bash
python3 -m http.server 8787 --bind 127.0.0.1   # file:// 下 Clipboard API 不生效
```

完整工作流（定主线 → 查资料做事实表 → 分屏 → 写 spec → 修到无提醒 → 逐屏看图 → 发布）见 [SKILL.md](SKILL.md)。

## 比原版多了什么

**两个块**（`scripts/lifeline.py`）

- `poems` 作品系年：一件作品一条，篇名加粗、右侧标年份、下面配最有名的一句，可带小注
- `timeline` 年表：左侧年份、一根竖线、右侧事件，圆点逐个呼吸，适合一屏之内快进几年

字段说明在 [`references/spec.md`](references/spec.md)，两份示例在 [`examples/`](examples/)。

**排版修正**

- `poems` 左侧圆点原来画在卡片框外，挪回框内，正文左边距同步让位
- 卡片高度测量公式与实际绘制不一致（每行多算 8px，三行虚高 24px），统一成 `row_h()`
- 卡内间距：标题区 50（`head_gap` 可调）、作品之间 22（`row_gap` 可调）、篇名到名句留 12
- 屏内富余高度：块间距上限从 +46 收到 +34，末块可吸收剩余空间，不再整块堆在卡片下面
- `plaque` 外层米色空框可关（`"card": false`）

**发布相关**（两个新脚本）

- `scripts/copy_page.py`：生成「点按钮复制」的页面。按钮把渲染后的 `<svg>` 写进剪贴板 `text/html`，粘进公众号才是图。⌘A 全选和开发者工具的 Copy element 只会塞 `text/plain`，粘出来是一坨 `<text x="118"…>` 代码，这两条路都试过，不行。
- `scripts/wechat_draft.py`：走 `/cgi-bin/draft/add` 建草稿，正文按原样存，不过编辑器那道清洗。需要 `WX_APPID`、`WX_SECRET` 和一张封面图。

## 依赖

- Python 3：出图只要这个，标准库够，不用装 Pillow
- Pillow：逐屏截图、录屏、图标总览用，可选
- 浏览器（Chrome / Edge / Chromium）：逐屏截图用 `scripts/shots.py`，本机已有的就行
- Playwright 的 Chromium：`scripts/preview.py` 用，可选，装了才有多一张总览
- ffmpeg：录屏用，可选
- 字体：默认按思源宋体量字宽，没有就依次找 Noto Serif CJK、宋体；可用 `--font` 或 `LIFELINE_FONT` 指定。字宽按本机字体算，读者手机字体不同时长行可能略宽，标题留点余量更稳

## 局限

- 引擎只管排版和动画，事实靠查资料。生成前照 [`references/research.md`](references/research.md) 核对每个年份和系年，生卒年有争议的就只写年份
- 不支持 `image` 元素，要图只能写 SVG 插画块
- 公众号编辑器里 SVG 太大会卡，`lint` 超过 400KB 会提醒
- 编辑器粘不进去时（账号侧灰度清洗），只能走草稿箱脚本，或者退回切图

## 许可

原项目仓库里没有 LICENSE 文件，GitHub 接口返回的 license 为 null，版权默认归原作者。这份改造版只包含我的改动与新增文件，原引擎代码未做许可声明。**如果要公开分发整包，请先联系原作者取得许可**，或把 `poems`、`timeline` 两个块提成 PR 回原仓库。

个人、团队内部使用没有问题。引用原项目时请保留上面的来源链接。
