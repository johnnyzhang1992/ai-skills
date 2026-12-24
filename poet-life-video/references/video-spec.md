# 成片技术规格（**未定稿**）

## 封面标题压在画面上是正常的，不要为此重出图

**封面必须有标题**，所以不能套用正文帧那条「天空带不足就不配字」。
正确做法是**坐标钉死，用描影/晕解决可读性**——2026-12-15 李白封面实测：

- 「李白」200/216、右 200、顶 190，**第一个字直接压在淡白的月亮上**，靠白晕照样读得清；
- 左列小字横穿城阙与云带，`--ink`（墨字白晕）三档都立得住。

**要量的不是"有没有干净天空带"，而是两件事**：

1. **末字底别撞主体**。量主体（人头、船篷）从哪一行开始：
   ```python
   for y in range(600, 900, 10):
       if sum(1 for x in range(560,760) if g.getpixel((x,y)) < 120) > 25:
           print('深色实景起 y≈', y); break      # 实测 730
   ```
   左列 62/70 从 220 排到 702，离 730 还有余量 → 可用。
2. **判据要用「连续暗像素」，不能用行均值**——天空本身是淡蓝到米白的渐变，
   行均值会把渐变误判成实景（实测四行都报 y≈120，而真实挡字线在 448/730）。

### 竖排副题别用破折号

`七〇一 — 七六二` 里的 `—` 竖排会转成竖线，且与上下字之间断开，看着像两个符号。
改成 **「七〇一至七六二」**，或干脆换内容（`唐·蜀中·当涂`——用「·」，与出处列同一套写法）。

### 亮底用 `--ink`

字区均值 >150 就上墨字白晕（`--ink`：字 `(28,26,24)` 配晕 `(255,255,253)`）。
李白封面字区均值 **199–207**，白字版明显比墨字版糊。
用户定过"字幕全部白色"，但那是**正文字幕**；封面标题走 `--ink` 是《湖心亭看雪》定稿的做法。

## 封面简介卡片：纯色、居中、半透明 215

封面下方三分之一放简介卡片。实测参数（1080×1920）：

```bash
add_cover_credits.py 封面.png --out 封面-题字.png \
  --title 李白 --size 220 --step 238 --right 190 --top 175 --ink \
  --bio "李白（701年—762年），字太白，号青莲居士，唐朝浪漫主义诗人，被后人誉为「诗仙」。" \
  --bio-wrap 780 --bio-top 1240 --bio-size 50 --bio-step 74 \
  --card-pad 54 --card-pad-v 46 --card-alpha 215
```

| 参数 | 值 | 为什么 |
|---|---|---|
| `--card-alpha` | **215** | 255 像贴白纸；235 仍偏实；**195 以下深色船木纹开始吃掉第三行的对比**。215 能透出器物轮廓又不伤可读性 |
| `--card-pad` / `-pad-v` | 54 / 46 | 文字不能贴边 |
| `--bio-wrap` | 780 | **标点优先断行**：660 和 820 会把「字太白」切成「字太／白」 |
| `--bio-top` | 1240 | 卡片下缘 1530。平台底部信息区约 18%（y>1574 有风险），1290 那版下缘 1580 刚好越线 |
| `--card-radius` | 10 | 直角太硬，大圆角太像 App 弹窗 |
| 不做高斯模糊 | — | 羽化会留脏边；用户明确要"纯色、无晕影、清爽" |

### 简介文案用词条式一整句

> 李白（701年—762年），字太白，号青莲居士，唐朝浪漫主义诗人，被后人誉为「诗仙」。

**不要拆成「字太白／号青莲居士／世称诗仙」三行**——那是标签堆叠，读起来像表格。
一整句 + 自动折行，才是正式介绍的样子。

### 卡片位置 vs 画面内容的取舍

卡片越高越盖人物（佩剑、手），越低越可能被平台 UI 压。
实测 1240–1530 是平衡点：盖住袍子下摆（次要），露出陶壶、橹、礁石（生活填充物，不能盖）。

## wan2.7-image 跑通整条链（2026-12-15 实测）

| 环节 | 结果 |
|---|---|
| 参考图 | **支持 0–9 张**，`content[]` 里放多个 `{"image": ...}`；接受公网 URL 或 **base64**（`data:image/jpeg;base64,`）。PNG **不能带 alpha**，宽高各 240–8000，单张 ≤20 MB |
| 端点 | **同步** `/services/aigc/multimodal-generation/generation`，12–14 秒直接返回，**不用轮询**（异步 `/services/aigc/image-generation/generation` 也可用） |
| 组图 | `enable_sequential: true`，**n 上限 12**；13 镜要拆成 12 + 1 |
| 跨镜一致性 | 12 张一次出，**同一副骨相、幞头软带、白袍革带贯穿**；年龄递进正确（无须少年→黑须中年→花白→白须驼背） |
| 无人镜 | 明写「画面里没有人」→ 出的是空舟衣冠，**没补船夫** |
| 计费 | 纯文生图 `input_tokens 2887`；挂 1 张锚点做组图 **16676**；挂 2 张 base64 单图 **19219**。参考图按 token 计价，**成本是文字的好几倍** |

### 一次调用出全片：63.7 秒 / 12 张

比即梦逐张建节点快一个数量级，且不花积分。适合**分镜验证**：先看构图、人物、年龄递进对不对，
确认了再用正式模型重出。

### 渲染提速：`--draft`

| | 13 屏 141 秒成片 |
|---|---|
| 正式（3× 上采样消顿挫 + medium） | **9 分 51 秒** |
| `--draft`（不上采样、推拉退化为定倍、veryfast） | **28.5 秒** |

单镜 11 秒实测：正式 48.5 s vs 草稿 1.9 s。**瓶颈就是 3× 上采样**，不是编码。
草稿阶段用 `--draft`，只在最后定稿时跑正式。

⚠ `--draft` 把推拉退化成定倍，所以画面是静止的——运动检测会报 0.0%，
**这不是"叠层盖死画面"那个坑**，别误判。查运动必须用正式模式。

### 另一个坑：别为叠层预留 `-loop` 输入

给字幕/信息层预留 13 路 `-loop 1 -t 全时长` 输入但滤镜里不用，
ffmpeg 会**真的去解码**那 13 条图像流，白耗近十分钟。叠层用单帧 PNG 直接 `-i` 即可。

## 渲染路线 B：HyperFrames（2026-12-24《王维》实测）

同一份 `storyboard.yaml` + `--timings`，换 headless Chrome 逐帧渲染。
**《诗人传》这种片（88–160 s、13–19 屏、大半屏是推拉段）——有 Node 就优先用 B**：
正式档从约 10 分钟降到 2 分钟，还能实时预览调信息层位置。没装 Node / 要交剪映 / 体积敏感时走 A。

### 怎么选 A / B（按视频情况）

| 视频 / 环境情况 | 选 | 为什么 |
|---|---|---|
| 片长 ≥ 100 s、屏数 ≥ 13（《王维》157s 19 屏） | **B** | A 正式档约 10 分钟；B **2 分钟**（4 worker+静止帧去重） |
| 推拉段多/长（`zoom` 里 in/out 过半，或单屏 ≥ 8 s） | **B** | A 要 3× 上采样（3240×5760）压 zoompan 抖动；B 连续 GPU 变换 |
| 要**多轮**调信息层位置/排期（这技能常态） | **B** | `hyperframes preview` 实时拖时间轴；A 只能 `--draft` 重渲再抽帧 |
| 要批量（一组诗人/多版） | **B** | 一诗人一工程，可并行；支持 batch/Lambda |
| 片长 ≤ 60 s 的短片、只出一次不改 | **A** | 一条 ffmpeg 命令，零依赖 |
| 本机没装 Node 22.19+ / chrome-headless-shell | **A** | 一次性安装：Node 包 + 105MB shell（国内走 npmmirror，见 `gushi-poem-video/references/pitfalls.md`） |
| 要交剪映素材包 | **A** | 剪映流程只认 ffmpeg 产物 |
| 体积/上传带宽敏感 | **A**；或 B 加 `--crf 22~24` | 《王维》发布版 107MB vs B crf19 183MB（约 1.7–1.9×） |

**工作流**：排期/信息层未定 → A `--draft`（22 秒出片看排期）或 B `hyperframes preview` 交互调；
定稿出片按上表选——两路吃同一份 storyboard 与 timings，可互相对照（SSIM 0.964–0.985，时间/字幕/响度逐位一致）。

```bash
cd <诗人目录>
~/ai-skills/poet-life-video/.venv/bin/python3 \
  ~/ai-skills/poet-life-video/scripts/plan_to_hyperframes.py storyboard.yaml \
  --timings narr_shots.json --narr-file narr/念白V1.mp3 \
  --layers info-layers --info sheets --loudnorm -15 --check     # 生成 build/hf/ 工程 + lint
# 看过 lint 再：…… --render   → build/hf/成片-hf.mp4（--crf 19 默认）
```

| 项 | 路线 A `build_video.py` | 路线 B `plan_to_hyperframes.py` |
|---|---|---|
| 时间轴 | `compute_timeline()` | **同一函数**（import build_video.plan） |
| 溶解 | `xfade`，offset=offsets[i-1] | `<img class="scene clip">` + GSAP opacity 0→1，`--trans` 秒 |
| 推拉 | `zoompan` 3× 上采样 | GSAP scale：`in 1.00→1.06` / `out 1.10→1.00` / `none` 静止+`data-hold` |
| 信息层 | `overlay enable=between(t,b0,b1)` | 同一个 `info-layers/<id>.png`，`data-start=bounds[i]`、`data-duration=b1−b0`（默认硬切，`--layer-fade` 可淡入淡出） |
| 尾 | `tpad clone` + `fade=t=out:st=total−0.9` | 末镜 `data-duration` 加 `--tail` + `#fadeout` 黑幕 tween 0→1（同一时刻） |
| 音频 | 整段 `--narr-file` 或逐镜 `adelay+amix+afade+alimiter`（无 loudnorm） | **仍调 `build_video.py --audio-only`**（同一链）；`--loudnorm -15` 可选，对齐发布版 −14.8 LUFS |
| 实测《王维》157.4s | 正式档约 10 分钟；draft 22 秒 | **2 分钟**（4 worker+静止帧去重），8 个时间点抽帧一致，SSIM 0.964–0.985，−14.8 LUFS 一致 |
| 体积 | 发布版 107MB（crf18+封面） | 183MB（crf19；别用 HyperFrames 默认 crf16→200MB+） |
| 依赖 | 只要 ffmpeg | Node 22.19+、FFmpeg、钉版本 chrome-headless-shell（国内走 npmmirror，见 gushi-poem-video/references/assembly.md） |

**改 `build/hf/index.html` 时注意**：`window.__timelines["main"] = tl` 必须存在且 `paused:true`
（HyperFrames 靠 `tl.seek(t)` 取帧，墙钟 CSS animation 不可用）；静止段加 `data-hold` 否则 lint 报 `dead_stretch`；
每个 clip 要有 `id` 否则报 `studio_missing_editable_id`；GSAP 用 `templates/gsap.min.js`（别用 CDN）。
