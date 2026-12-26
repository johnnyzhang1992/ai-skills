# 诗人传 · 生产流程（v2，2026-12-18 按杜甫期实做复盘）

> 依据：李白（13 屏 88s）＋杜甫（17 屏 136s）两期实做，脚本已全部验证可用。
> 技能正本 `~/ai-skills/poet-life-video`（workbuddy 软链同份），本文是**流程视图**，不重复样式细节。

## 一、总览：六步，先画面后文稿

```
① 定题查证 → ② 分镜与出图 → ③ 信息层 → ④ 旁白（迁就画面）→ ⑤ 配音与对齐 → ⑥ 合成交付
   0 积分        3 分/张         0 积分        0 积分            2 分           0 积分
```

技能里的规矩是**倒过来的**：先生成画面，再据画面写字。好处是旁白不会写长——画面承载多少，稿子讲多少。

## 二、交付物清单（一样都不能少）

一期片子必须交齐下面 6 件，缺一件就不算完：

| # | 交付物 | 落盘位置 | 生成方式 | 成本 |
|---|---|---|---|---|
1 | **封面**（题字 ＋ 底部信息卡 ＋ 系列行） | `sheets/title.png` | 即梦出底图 → `add_cover_credits.py` 题字/加卡 | 3 分＋0 |
2 | **每帧信息层**（角标／竖排／卡片，三块齐全） | `info/`＋`info-layers/` | `stamp_info.py` | 0 |
3 | **尾卡·纪年卡** | `cards/尾1-纪年.png` | `make_endcards.py` | 0 |
4 | **尾卡·作品卡** | `cards/尾2-作品.png` | `make_endcards.py` | 0 |
5 | **成片** | `<诗人>-诗人生平.mp4` | `build_video.py`（路线 A）／`plan_to_hyperframes.py`（路线 B） | 0 |
6 | **发布物料** | `发布文案.md`＋`贴片文案.md` | 手写 | 0 |
> 另需留档：`prompts/`（每镜提示词）、`sheets/resources.json`（图源溯源）、`narr_*`（双稿＋对照表）、`PROGRESS.md`（状态账本）。

**易漏清单**（实测漏过）：封面底部信息卡、封面系列行、纪年卡、作品卡、每帧的**竖排出处**、尾卡的页码/统计行。

## 三、逐步说明

### ① 定题查证（0 分）

- 建项目目录：`~/Downloads/诗人生平解说视频/<诗人>/`
- 查证纪律：每条带**日期 + 事实 + 来源**；两处来源对不上写「约」；异说并存在卡片里注明
- 纪年一律查 `scripts/nianhao.py` / `data/nianhao.csv`，**不手填**——天宝三载改「年」为「载」、乾元元年改回、年内改元（712 太极、756 至德）必复核
- 产物：`storyboard.yaml` 的 `info` 骨架（year / reign / age / place / events / quotes / qsrc）

### ② 分镜与出图（每张 3 分，唯一的大额支出）

- 一镜一幅完整 9:16，零文字；密度预算：**1 格 + 大事 + 作品 + 2×判词 ≤ 4 单元**
- 建立画布与节点，**节点建好不跑**，标题写「待生成」交给用户点
- 提示词四件套（每镜都带）：**风格块 / 场景 / 人物卡 / 禁项**
  - 风格块：细墨线 + 水彩薄涂 + 粗纹纸 + 平面化，禁光束/雾/景深/厚涂/3D
  - 人物卡：须、发、幞头、服色、体态 + 「不是武将/僧道」「绝不要满头白发」
  - 禁项：不出现文字印章水印；不出现桥栏电线公路玻璃
  - **色调分档**：暖 / 中性 / A-4 冷，跟命运走暗；全片最多一处深色高潮
- 同一人物跨帧统一，靠**服色 + 体态 + 手持物**三件套区分，不靠脸
- 交付：`prompts/s<N>.txt` 每镜提示词落盘


### 取图：只要最新生成的那张（硬规则）

```bash
python3 scripts/fetch_sheets.py --project-id <uuid> --nodes canvas_nodes.json \
        --outdir sheets --since <YYYY-MM-DD>
```

- **按 `createdAt` 取最大**，不按列表顺序——服务端返回顺序不是时间序，`resources[-1]` 拿到的是最旧那张
- 下载前**删目标文件**：`resource download` 遇到已存在文件返回 `code:7`，静默 catch 就会"以为下载了，其实还是旧图"
- 下载后**比对服务端 sha256**，不一致即失败
- `--since` 给日期，**早于该日期的镜集中告警**（说明重出没提交成功，或提交到了别的节点）
- 每张图把 `resourceId / createdAt / bytes / sha256` 写进 `sheets/resources.json`，事后可追
- 换图后**全量重转 png 再 stamp**：`stamp_info` 优先读 `{id}.png`，只补转改过的那几张会让其余屏继续用旧图

### ③ 信息层（0 分，纯本地 PIL）

- `stamp_info.py` 三块分区，全片字号固定不跳档：
  - **角标**（左上）：`年份 · 纪年 · 虚岁`，白字加描影，无底衬
  - **竖排**（右上）：只放**完整一联**，右列上句左列下句，出处标在右列上方；散文句不进竖排
  - **卡片**（底部居中）：一段叙述文案，自动折行，≤4 行
- 产出两份：`info/`（压平预览，给人看）、`info-layers/`（透明层，给合成用）
- ⚠ 铁律：**信息层绝不烤进原图**，否则 zoompan 会连字一起缩放位移

### ④ 旁白（0 分）

- 稿子迁就画面：哪一镜有几个信息单元，就说几句话
- 说书人腔、短句、有主语有谓语；**念诗必带引导语**、不报作者；报篇名就不念句
- 时长公式（`references/narration.md` 实测）：`字数 × 0.27 + 句数 × 0.85`
- 送 TTS 前必做三件事：
  1. **多音字/生僻字同音替换**（还→环、乾→钱、率→帅、琯→管、夔→奎、柩→就、稹→诊…）
  2. 破折号改标点（表结果→句号，表引出→冒号）；剥掉「」引号
  3. **用换行做节奏**：一镜一段，段间空行＝长停顿，段内 ≤22 字断行＝换气
- 双稿并存：`narr_v1.txt`（原字，人审）+ `narr_v1_tts.txt`（送稿）+ `narr_v1_map.json`（替换对照表）


### 审稿：旁白与信息卡必须并排给

**审的是"这一镜说什么 + 屏幕上显示什么"，拆成两份文件审等于让人在脑子里拼。**
每镜一块，四行齐全：

```
### s5 · 长安十年　35字 ≈10.4s
| 画面 | 高门外躬身递卷，门缝接；尘土、墙内一点灯火 |
| 角标 | 746 · 天宝五载 · 三十五岁 |
| 竖排 | 骑驴十三载 ／ 旅食京华春　（《奉赠韦左丞丈二十二韵》） |
| **卡片** | **献《三大礼赋》，玄宗奇之——只让他在集贤院待制。求官十年，得一个「待」字。** |
| **旁白** | **后来他进长安求官。十年，门都叩遍，卷都递尽，袍色洗白，一句话也没等到。** |
| 色调/推拉 | 冬日灰蓝 ／ out（从此开始退） |
```

- 旁白与卡片**同一屏内相邻**，不另起文件
- 字数、时长写在标题行，方便一眼看节奏是否均匀
- 判词/名句标明「只上屏不念」还是「上屏并念」
- 待核项（纪年、出处、异说）就地标注，别藏在文末

### ⑤ 配音与对齐（2 分，整段一次）

- `seedtts3` + 雄厚配音 `7595863434084749830`，**整段一次生成**（逐句 26 分 vs 整段 2 分）
- 下载音频 → `ffprobe` 量真实时长与每字速率
- 切镜时间轴：`align_shots.py`（静音段检测 + 按镜 DP）
  - ⚠ 实测：seedtts3 段间几乎无停顿，15 镜只切出 11 段，DP 无解 → 改用**比例主导 + ±2.5s 吸附真实气口**，极差 ≤0.10 可接受
- 对齐表落盘 `narr_shots_final.json`（每屏 start/end）

### ⑥ 合成与交付（0 分）

```bash
build_video.py storyboard.yaml \
  --timings narr_shots_final.json --narr-file narr/念白V1.mp3 \
  --layers info-layers --info sheets --out <成片>.mp4
```

**路线 B（HyperFrames，同一份排期）**——片长 ≥100 s / 屏数 ≥13 / 推拉段过半 / 要多轮调信息层或有 Node 环境时优先用 B（2 分钟 vs 约 10 分钟）；片长 ≤60 s、没 Node、要交剪映或体积敏感用 A。判据表见 `references/video-spec.md`。命令：

```bash
cd <诗人目录>
~/ai-skills/poet-life-video/.venv/bin/python3 \
  ~/ai-skills/poet-life-video/scripts/plan_to_hyperframes.py storyboard.yaml \
  --timings narr_shots.json --narr-file narr/念白V1.mp3 \
  --layers info-layers --info sheets --loudnorm -15 --render
# 先 --check 看 lint；输出 build/hf/成片-hf.mp4（默认 crf19，别用默认 16：体积翻三倍）
```

- 音频仍由 `build_video.py --audio-only` 出：整段音轨或逐镜 `amix+afade+alimiter` 与路线 A 同一链；
  `--loudnorm -15` 可对齐发布版响度（《王维》发布版 −14.8 LUFS），不给则保持 build_video 原始电平（−10.2）。
- 画面：溶解=GSAP opacity（`offsets[i-1]` 起、`--trans` 时长，中点落字同 `bounds`）；
  推拉 `in 1.00→1.06 / out 1.10→1.00 / none 静止`（`data-hold`）；`info-layers/<id>.png` 按 `bounds[i]..bounds[i+1]` 硬切；
  末镜延长 `--tail`（等价 tpad clone）后黑幕 `0→1` 淡出 0.9s。
- 依赖：Node 22.19+ 与钉版本的 chrome-headless-shell（**国内走 npmmirror 手动下，别让 CLI 自动下载**——
  踩坑记录见 `../gushi-poem-video/references/assembly.md` 顶部与 `pitfalls.md`；一次性装好放
  `~/.cache/hyperframes/chrome/chrome-headless-shell/`，脚本会自动探测）。
- 实测《王维》157.4s·19 屏·16 信息层·24fps：**2 分钟渲完**（原 ffmpeg 正式档约 10 分钟），
  8 个时间点抽帧与原 `成片-发布.mp4` 对照一致，响度 −14.8 LUFS 一致（加 `--loudnorm -15`）；
  crf19 183MB（原发布版 107MB）。`templates/gsap.min.js` 随技能入库，渲染不依赖 CDN。

- 推拉：前段 in（越登越高）→ 转折处 out → 结尾静止；`s3↔s12` 之类**同机位互文**
- 尾卡：`make_endcards.py` 出「纪年卡 + 作品卡」，各 3s
- 封面：`add_cover_credits.py` 题字（亮底用 `--ink` 墨字，暗底/要求白字则默认白字+黑描影）+ `--bio` 底部信息卡
- 发布物料：`发布文案.md`（主版/短版/钩子版）、`贴片文案.md`（压片分段文案）

## 四、目录结构（一期一套）

```
<诗人>/
├── storyboard.yaml        内容总控：旁白 + 信息卡 + 节点映射 + 色调 + 推拉
├── canvas_nodes.json      镜号 → 画布节点 ID（＋封面/念白）
├── PROGRESS.md            状态账本：画布 URL、逐镜状态、下一步
├── prompts/               每镜提示词 + cover.txt
├── sheets/                定稿图 s1–s14 + title.png（题字）+ resources.json（溯源）
├── info/ info-layers/     压平预览 / 透明叠层
├── cards/                 尾1-纪年.png、尾2-作品.png
├── narr/                  念白 mp3 + narr_v1.txt / _tts.txt / _map.json
├── build/hf/              路线 B HyperFrames 工程（index.html+plan.json+assets+成片-hf.mp4）
├── narr_shots_final.json  对齐表
├── 过程稿/                02-分镜与配音文案.md 等中间稿
├── 发布文案.md / 贴片文案.md
└── <诗人>-诗人生平.mp4
```

## 五、本期踩过的坑（已修进技能脚本）

| 坑 | 后果 | 修法 |
|---|---|---|
`resource download` **拒绝覆盖已存在文件**（code 7），错误被脚本吞掉 | 「以为下载了，其实还是旧图」，反复出同一个白袍 | `fetch_sheets.py`：先删目标 → 校验 `ok` → 比对服务端 sha256 |
产物列表**顺序不是时间序**，`resources[-1]` 拿到最旧 | 取到旧图 | 取 `max(createdAt)`，并把 resourceId/时间/sha 写进 `resources.json` |
`stamp_info` 优先读 `{id}.png`，只重转了改过的那几张 | 其余屏仍在用旧图出叠层 | 换图后**统一全量重转 png** 再 stamp |
`quotes` 传字符串被逐字迭代，「，」拆成空串 | `max()` 崩 | 先规整为 list，去句末句号 |
`age` 为 null / 「生」「身后」 | `int(None)` 崩 | 非数字年龄原样输出，不补「岁」 |
竖排「出处」超长顶出画外（《自京赴奉先县咏怀五百字》被切） | 字被裁 | 左右各留 56px 夹紧，**不缩字号** |
`end` 只能一张尾卡 | 纪年卡/作品卡二选一 | `items()` 支持 `end` 为列表 |
作品行超宽 | 诗题压到诗句上 | 诗句折两行、字号不动，占双高 |
换行时收尾标点「」』），落行首 | 排版错误感 | `while` 循环挪回上一行（单次挪动不够，「」，」会漏） |
故事型提示词只写「须短、清瘦」 | **面容狰狞**（杜甫封面第一版） | 脸部单列一章：脸型/肤色/眉/眼/嘴角 + 一串「不要狰狞、怒目、皱眉、颧骨高耸」 |
服装颜色低饱和（青灰） | 模型画成白袍 | 补「明显不同于白、米白、浅灰」+ 负向「不要白袍」 |

**《王维》期新增（2026-12-20）**

| 坑 | 后果 | 修法 |
|---|---|---|
`build_video --info` 默认值 `info`（烘好字的预览图）与 `--layers info-layers` 同用 | **每条信息出现两遍**（用户抓包：s1b 字幕重叠），且烘底层被 zoompan 带偏 | 脚本防呆：给了 `--layers` 未显式 `--info` 时自动退回 `--panels` 原图（c1c952c） |
`build_video.py` 逐镜旁白路（无 `--narr-file`）amix 没接输入标签 | 残留 bug：ffmpeg 报 `adelay:default has output 0 (a1) unconnected`，逐镜旁白合成直接失败 | 2026-12-24 补 `[a{i}]` 前缀标签（`render()` 与 `audio_only()` 同修） |
`build_video --audio-only` 没有 `--loudnorm` | 发布版 −14.8 LUFS，HF 直出 −10.2 LUFS 偏响 4.6dB | 加 `--loudnorm -15`（`plan_to_hyperframes.py` 透传）；不给则保持 build_video 原始电平 |
HyperFrames 路线末镜块没延 `--tail` | 最后 1.2s 变全黑、只剩声音（原版是 tpad clone 定格+淡出） | 末镜 `data-duration` 加 `--tail`；`#fadeout` 在 `total−0.9` 淡出 |
`add_cover_credits --bio-wrap` 默认 0 = 不折行 | 简介卡冲出画面左缘 | 必传 `--bio-wrap 820`（≈卡宽-内边距）；脚本无 cols 时自检 IndexError 也已修（17549f9） |
封面 series 列（诗人传 其三）右缘留白硬编码 56px | 用户反馈太贴边 | 加倍到 112px，已进常量（adb6d4a） |

**《李贺》期新增（2026-12-25）**

| 坑 | 后果 | 修法 |
|---|---|---|
| 字幕换点在溶解**中点**（bounds=offset+trans/2） | 画面才换一半（推拉/溶解进行中）字就翻了，看着像字幕抢拍 | **换点改到溶解结束**（bounds+trans/2）：溶解全程保留上一镜字幕，换完才翻（build_video.py overlay enable 窗口，用户规则） |
| 标题屏另起炉灶写了横排 `title_layer()`（已回滚删除） | 与技能既有封面规范打架，用户打回 | **封面规则只有一套**：`add_cover_credits.py` 烘题字——竖排主标题（右上 size 200）＋右侧竖排系列行「诗人传|其N」（字号=主标 24%）＋底部信息卡（--bio --bio-wrap 820）；题字区灰度>150 用 --ink；先 --measure 量主体顶端避开；storyboard `title:` 段必设 **`zoom: none`**（烘字图不许推拉）；stamp_info 不出 title 层 |
整篇旁白拼成一串送 TTS | 镜与镜之间没气口，语音连成坨 | 送稿**每镜一段、段间空行**；破折号改句号（narration.md） |

## 六、成本基线

| 项 | 单价 | 杜甫期实耗 |
|---|---|---|
出图 | 3 分/张（Seedream 5.0 Flash·1.5K） | 15 张 ≈ 45 分（含重出） |
念白 | 2 分/整段 | 2 分 |
信息层 / 尾卡 / 题字 / 合成 / 环境声 | **0**（本地 PIL + ffmpeg + Final Cut 音效库） | 0 |
| **合计** | | **≈47 分** |

## 七、还没定的事（`references/open-questions.md` 遗留）

1. 信息层与推拉分层的最终取舍（现做法：分层，字不随画面缩放）
2. 系列命名：`诗人传` 是否固定；集数顺序（李白＝第一集，杜甫＝第二集）
3. 封面底部系列行（「《诗人传》第 N 集。用 X 幅画走完一个人的一生。」）——杜甫期尚未烤进封面
4. 成片体积：CRF18 下 136s ≈ 112 MB，是否再出 CRF23 发布版

## 李贺期（2026-12-24）流水线补记

### align_shots 尾部粘连的处理
- 默认 `--d 0.18 --noise -33` 会把句间换气漏掉 → 尾部两三镜整段崩（时长归零/吃 10s）
- 有效参数：`--d 0.05 --noise -24`；仍崩时**不要硬用**：
  1. 单独对崩掉区间跑 `silencedetect=noise=-24dB:d=0.05` 列出真实换气
  2. 按语义（句尾。）挑边界，**手工改 narr_shots.json** 的 start/end
  3. 极差判据 ≤0.05 是理想值；TTS 自身快慢导致 0.15–0.2 的极差可接受，
     但**边界绝不能切在语音段中间**（卡片会在念到一半时翻页）
- 每镜字数别数标点（脚本已处理）；手工修时同样按「句尾逗号不算边界」优先选句号后

### 审稿文档必须把「信息卡片」一起交（2026-12-26 刘禹锡期用户要求）

交用户审稿时，**不能只给旁白表**——用户要一眼看到成片里每一屏**所有字**。
`解说旁白_V*.md` 每镜四块齐全：

| 块 | 内容 | 来源字段 |
|---|---|---|
| 角标 | `772｜1岁｜大历七年｜东都·洛阳` | info.year/age/reign/place |
| 右上竖排名句 | 一联两行（`／` 分隔） | info.quotes |
| 朱红判词（有则列） | `时号「二王、刘、柳」` | info.turn |
| 底部卡片正文 | 一条考据叙述 | info.text |
| 旁白 | 该镜念白 | shots[].narration |

另附：标题屏（封面题字＋卡片＋旁白）、**尾卡两张的说明**（纪年行数＋来源行、作品清单＋尾注）。
生成方式：从 storyboard.yaml 脚本导出（别手抄，改一次 yaml 重导一次，防两份漂移）。
配套：`分镜与配音文案.md` 另给一份含 scene/色调/推拉的完整视图供通读。

### build_video 前置清单（每期都会踩）
- `sheets/title.png` 必须存在，且必须是**烘好题字的封面图**（`add_cover_credits.py`：
  竖排主标题＋系列行「诗人传|其N」＋底部信息卡；`--measure` 避主体，题字区灰度>150 用 `--ink`），
  底图都没有才 `cp sheets/cover.png sheets/title.png` 补一张再烘；storyboard `title.zoom: none`
- `build/` 目录先 mkdir（ffmpeg 不自动建目录，报 No such file or directory）
- `--timings` 的 shot 名必须等于 storyboard 镜号（pN 不是 sN）
- 渲染完响度通常 −12 上下，发布版再过一遍
  `ffmpeg -c:v copy -af loudnorm=I=-16:TP=-1.5:LRA=11 -c:a aac -b:a 192k`

### ⚠ make_endcards 的 wrap 不许静默截断（2026-12-26 刘禹锡期发现）

老版 `wrap(..., maxlines=2)` **超行直接丢弃**——李贺期纪年卡 796/809/810/812 四行
被截在句中（"…每"），而且 `make_endcards` 还打印"✓ 11 行"看不出来。已交付的成片也带着。

修法（两期已同步）：`wrap` 默认**不截断**；字号 31→29→27 逐档试，行高按行数动态给
（1 行 78 / 2 行 106 / 3 行 132 / 4 行 158），总高 > H−160 才降一档。

配套纪律：
- **每年 events 合计 ≤28 字**（31 号字一行约 14 字，卡片给两行）——
  写 storyboard 时就按这个控制，超了合并/删字，别指望排版兜
- 出卡后看一眼"最多 N 行"那行输出，>2 行就要回去精简
- 李贺期已按此精简重出（卡＋成片）

### make_endcards.py 是逐期复制品，不是通用脚本
从上一期复制后必改四处：`header` 标题/副题、`据…` 来源行、`WORKS` 清单、
`存诗…此选N` 尾注。⚠ `cn()` 要防 `age=None`（storyboard 有纪年无年龄的行）。
