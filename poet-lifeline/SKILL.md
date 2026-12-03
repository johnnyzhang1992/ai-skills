---
name: poet-lifeline
description: 诗人足迹长图——把一位诗人（或任意文人）的一生做成一张超长的动态 SVG（每屏 750×1000，3:4，可直接粘进公众号），再录成 3:4 竖屏视频。封面是「足迹线路图」，一条主线从出生地一路走到终老之地；每屏讲一个时期，配这一阶段写下的作品（篇名 + 系年 + 名句）和逐年事件表。基于 z-life-trajectory（tjxj/z-skills）改造，新增 poems 作品系年块与 timeline 年表块，并附公众号粘贴页和草稿箱脚本。触发词：诗人足迹、诗人年谱、诗人的人生轨迹、李白足迹、杜甫足迹、苏轼足迹、诗词人生长图、诗人传记长图、作品系年、诗人作品年表。
---

# 诗人足迹长图

输入一位诗人（最好再加一个由头：诞辰、忌日、新书、纪念日），输出：

- 一张超长动态 SVG：封面 + 12~18 屏，每屏 750×1000，公众号里一屏一屏往下滑
- 一段 3:4 竖屏视频（1080×1440，无声），每屏停一会再缓动滑到下一屏；配乐、配音在剪辑软件里加

引擎来自 [z-life-trajectory](https://github.com/tjxj/z-skills)；诗人版加了 `poems`（作品系年）和 `timeline`（年表）两个块，修了几处卡片排版，并补了公众号粘贴页与草稿箱脚本。做企业家、运动员等非诗人题材同样能用。

## 工作流（照做，不要跳步）

### 1. 定由头和主线

- 由头：为什么是现在？辞职、退休、去世、获奖、新书、周年。有由头就写进封面 `cover.news`
- 主线：用一句话说出这个人的一生，比如「600 美元起家，33 年做到 5 万亿」。封面的大数字（`big`）和前缀（`kicker`）从这句话里来

### 2. 查资料，做事实表

读 `references/research.md`。要点：

- 先查权威来源：本人或机构官方、维基百科、主流媒体的长篇报道和人物特写
- 每条都记下**日期 + 事实 + 来源**；数字至少两处来源对得上，对不上就写「约」
- 挑 15~40 个节点，其中 3~5 个是能画成图的数字（金额、人数、天数、排名），1~3 句本人原话
- 敏感事件只写可归因的事实（「《XX》报道称」「董事会宣布」），措辞中性；不写与公共事件无关的私人个体姓名

### 3. 分屏

读 `references/design.md`。要点：

- 封面 + 12~18 屏。每屏一个时期，`title` 写这一段发生了什么（12 字内），`sub` 补一个具体细节
- 每屏 3~5 个块，至少一个插画或图表块；不要连着两屏只有站点
- 做诗人时，每屏末尾固定挂一张 `poems` 卡，列这一阶段写下的 2~4 件作品（篇名 + 系年 + 名句）；行旅密集的时期配 `timeline` 快进
- 全片最多一屏 `"dark": true`，留给高潮（最大的那个数字）
- 最后一屏用 `terminus` 收住主线，再接一条 `lifebar` 总结一生
- 主题色：`terra`（陶土橙，默认）、`indigo`（科技、金融）、`jade`（科学、文化、自然，诗人常用）、`crimson`（体育、政治、戏剧性人物）

### 4. 写 spec（JSON）

照 `references/spec.md` 写，可以直接复制 `examples/li-bai-poet.json`（诗人版示例）或 `examples/jensen-huang.json`（企业家版）改。要点：

- 站点标题 18 字内，说明文字每行 26 字内、最多两行；超了引擎会自动换行，但版面会挤
- 作品系年用 `poems` 块，`year` 有争议的写「约」，两说并存的在 `note` 里注明
- 想让某些词绝对不出现，写进 `forbid`，出现就报错
- `sources` 写资料来源，显示在最后一屏底部

### 5. 生成，修到没有提醒

```bash
python3 scripts/lifeline.py build person.json -o person.svg --strict
```

| 提醒 | 意思 | 怎么改 |
|---|---|---|
| `OVERFLOW` | 某行字超出右边界 | 缩短这行字，或拆成两行 |
| `CROWDED` | 这屏内容比可用高度多 | 删字、把站点换成 `compact`，或拆成两屏 |
| `SPARSE` | 这屏内容不到六成高 | 补一个插画块（`card`、`counter`、`icons`）或再补一站 |
| 站名太长 | 封面线路图的站名放不下 | 站名缩到 5 字左右 |
| 未知块类型 | `type` 拼错，或插件没加载 | 对照 `references/spec.md`，检查 `plugins` |

### 6. 逐屏看图（必须）

```bash
python3 scripts/shots.py person.svg -o shots -p 1,4,11
```

只依赖本机已装的 Chrome / Edge / Chromium，不用另下 Chromium。看 `shots/s01.png`（动画刚开始）和靠后的几屏（动画基本到位）。检查：字压字、图标压字、卡片里的字出框、大片空白、深色屏对比度、主线和站点圆点是否对齐。有问题改 spec 重新生成。

装了 playwright 也可以用它那一版，会多给一张总览：

```bash
python3 scripts/preview.py person.svg -o preview -t 1,4
```

先看总览 `preview/t4_sheet.jpg`，再一屏一屏打开 `t4_sNN.png` 和 `t1_sNN.png`。

### 7. 放进文章（可选）

在文章里想放长图的地方单独起一行写 `<!-- lifeline -->`，然后：

```bash
python3 scripts/lifeline.py embed person.svg 文章.md
```

再次执行会更新同一处。最后检查一遍文章：`python3 scripts/lifeline.py lint 文章.md`

### 7b. 粘进公众号编辑器（验证过可用）

不要用 ⌘A 全选，更不要用开发者工具的 Copy element，那两样都会把源码当纯文本塞进剪贴板，粘出来是一坨 `<text x="118" y=…>` 代码。

生成一个带复制按钮的页面，按钮把渲染好的 `<svg>` 节点写进剪贴板的 `text/html`：

```bash
python3 scripts/copy_page.py person.svg -o person-copy.html
cd 那个目录 && python3 -m http.server 8787 --bind 127.0.0.1   # file:// 下 Clipboard API 不生效
open http://127.0.0.1:8787/person-copy.html
```

点「复制长图」，按钮旁出现「已复制（富文本）」再去编辑器 ⌘V。粘完必须用手机预览确认：动画在跑、宽度没被裁、字号能看清，编辑器里的样子不作数。

编辑器这条路走不通（粘进去仍变代码，或 svg 被剥），改走草稿箱接口，不过编辑器那道清洗：

```bash
export WX_APPID=wx...  WX_SECRET=...
python3 scripts/wechat_draft.py person-copy.html --title "标题" \
    --thumb 封面.png --dry      # 先看正文 KB 和动画数，确认 svg 在
python3 scripts/wechat_draft.py person-copy.html --title "标题" --thumb 封面.png
```

草稿必须有封面图（`thumb_media_id`）。建完去后台草稿箱打开、手机预览，再发表。

### 8. 录视频（可选）

读 `references/video.md`。

```bash
python3 scripts/record.py person.json --plan                         # 看每屏停多久
python3 scripts/record.py person.json -o person.mp4 --test 1,8,40     # 抽几帧看
python3 scripts/record.py person.json -o person.mp4                   # 录视频
```

录完用 ffmpeg 抽 3~4 帧看看（开头、某次切屏中间、深色屏、结尾），再用 `ffprobe` 确认时长和分辨率。

## 现成的块不够用时

给这个人物写定制插画块（比如乒乓球台、Apple II、显卡风扇），放在 spec 同目录的 .py 里，用 `plugins` 加载。读 `references/custom-blocks.md`，参考 `examples/jensen_blocks.py`。

## 硬规矩

- 每屏 750×1000（3:4），整张图宽 750；视频 1080×1440
- 公众号兼容：不用 id / defs / style 元素 / script / 滤镜 / 渐变 / url(#) / use / clipPath / mask / image；动画只用 SMIL，全部 `repeatCount="indefinite"`；SVG 里没有空行，不出现全角句号「。」；最小字号 13。`lint` 会查
- 事实：每个日期和数字都要有出处；拿不准就写「约」「据报道」；敏感事件写可归因的事实，不下判断
- 标题不用夸张词（震惊、封神、炸裂、逆天之类）
- 不加署名框、二维码、水印
- 图标只用 `references/icons.md` 里的 50 个，或者在插件里自己画；不引用外部图片

## 文件

```
scripts/lifeline.py      引擎：build 生成长图，lint 查公众号兼容，icons 出图标总览，embed 放进文章
scripts/icons.py         50 个会动的小图标
scripts/preview.py       定格截图：每屏一张 PNG + 总览（要 playwright）
scripts/shots.py         逐屏截图，只借本机浏览器，不用装 playwright
scripts/record.py        录成 3:4 竖屏视频（无声）
scripts/copy_page.py     生成「点按钮复制」的页面，供粘进公众号编辑器
scripts/wechat_draft.py  走草稿箱接口直接提交带 svg 的正文，绕过编辑器清洗
references/spec.md       spec 字段和 24 种块
references/design.md     分屏和版面
references/research.md   查资料和事实核对
references/custom-blocks.md  写定制插画块
references/icons.md      图标清单
references/video.md      录视频
examples/li-bai-poet.json   诗人版示例（李白，14 屏，含 poems 与 timeline）
examples/jensen-huang.json  企业家版示例（黄仁勋）
examples/jensen_blocks.py   6 个定制插画块的写法示例
```
