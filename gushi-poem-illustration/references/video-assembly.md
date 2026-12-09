# 成片：把一组图合成视频

六帧图出齐之后的最后一步。做出来的是那两条参考视频那种"会动的明信片"——不是真动画，是图片序列加轻微推拉。

本文所有命令都在本机实跑过（ffmpeg 9.1，2026-12-08 装），路径相对本技能根目录。

## 先看参考视频的底细

《渭川田家》那条：7 个画面、6.92 秒、**视频轨 2.0 fps**，每镜约 1 秒。《定风波》那条：8 镜、7.92 秒、同样 2 fps。

2 fps 不是任何拍摄或视频模型会输出的帧率——**它说明这两条片子是图片序列合成的**，每张图停一秒，再叠一点推拉。这解释了两件事：

- 它们为什么"密度高、运动少"：一镜一图，力气全在画里。
- 我们不需要生成视频也能达到同样效果；真要用视频模型（即梦 `node create video`，`first_last_frame` 或 `m2v`），那是另一种活法，每镜都花积分。

## 三条硬规矩

**一、分镜板不进成片。** 六格分镜板只用来定构图与光位，格子上有分隔线、有一格六句话的密度，进成片立刻露馅。

**二、封面就是末帧。** 末帧被设计成收尾的大景（《滁州西涧》是船横在水面上那格），它就是封面。要做两件事：另存一张无损 PNG 给平台上传，再把同一张内嵌进 mp4（见下面"命令四"）。

**三、不硬塞念白。** 七言一句念出来约 2.2 到 2.5 秒；每帧 1.5 秒时，前两句根本读不完。要么按句子重排画面时长（总长会拉到 10 秒以上），要么干脆用环境声。《滁州西涧》最后选了雨声：这首诗的好在"无人"，让人声占住声音反而把画面压住了。

## 时长与节奏

| 做法 | 参数 | 观感 | 六帧总长 |
|---|---|---|---|
| 硬切 | 1 秒／张 | 翻页感，适合看分镜 | 6.0 秒 |
| 溶解＋推拉 | 0.3 秒溶解，1.5 秒／张 | 一条长镜头，成片用这个 | 7.5 秒 |

溶解会吃掉重叠时长，所以 **总长 = n × 单张 −(n−1) × 溶解**。六帧即 6×1.5 − 5×0.3 = 7.5 秒。

## 推拉：每镜的运动要跟情绪走

《滁州西涧》实测排法，可直接复用为模板：

| 镜 | 运动 | 为什么 |
|---|---|---|
| 一 景起 | 推近 1.00→1.10 | 视线往主体里去 |
| 二 抬头 | 推近 1.06→1.14 ＋ 上摇 | 跟着声音往上看 |
| 三 起势 | 推近 1.00→1.12 | 压力往镜头来 |
| 四 最急 | 推近 1.06→1.16（最快） | 这一镜最动，镜头也得动 |
| 五 转静 | **拉远** 1.12→1.00 | 退开一步，把空处让出来 |
| 六 落定 | **拉远** 1.10→1.00 | 一直退到底 |

一条原则：**前半段推、后半段拉**，推拉交界的地方就是情绪的转折。

## 命令一：硬切版

不要用 concat demuxer 写 `duration`，它会多吃时长（六张 1 秒实测出了 4 秒／多一帧）。改成逐图 `-loop 1 -t` 再 concat：

```bash
ffmpeg -y -loop 1 -t 1 -i a.png -loop 1 -t 1 -i b.png -loop 1 -t 1 -i c.png \
 -filter_complex "[0:v]fps=24,scale=1080:1920,format=yuv420p[v0];\
[1:v]fps=24,scale=1080:1920,format=yuv420p[v1];\
[2:v]fps=24,scale=1080:1920,format=yuv420p[v2];\
[v0][v1][v2]concat=n=3:v=1:a=0[out]" -map "[out]" \
 -c:v libx264 -crf 18 -preset medium -movflags +faststart out.mp4
```

## 命令二：溶解＋推拉版

推拉用 `zoompan`，**先把图放大到两倍再做**，否则缩放会有台阶感。`z` 按每帧步进，`d=1` 表示每帧出一帧。

**⚠ 带字版一律不许推拉。** 字烤进图里再被 `zoompan` 放大，等于对文字做重采样，笔画立刻发虚——实测把成片抽帧 1:1 看，笔画边缘糊成毛边，缩到 300 px 宽几乎读不出。两条出路：要么纯静止不做运动（推荐），要么把图与字分两层、只推拉画面层。

```bash
# 六帧各 1.5 秒、24fps、溶解 0.3 秒；moves 里是 (起始缩放, 方向, 幅度)
ffmpeg -y \
 -loop 1 -framerate 24 -t 1.5 -i in_01.png \
 -loop 1 -framerate 24 -t 1.5 -i in_02.png \
 -loop 1 -framerate 24 -t 1.5 -i in_03.png \
 -loop 1 -framerate 24 -t 1.5 -i in_04.png \
 -loop 1 -framerate 24 -t 1.5 -i in_05.png \
 -loop 1 -framerate 24 -t 1.5 -i in_06.png \
 -filter_complex "\
[0:v]scale=2160:3840:flags=lanczos,zoompan=z='min(1.00+0.002778*on,1.10)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps=24,format=yuv420p[v0];\
[1:v]scale=2160:3840:flags=lanczos,zoompan=z='min(1.06+0.002222*on,1.14)':x='iw/2-(iw/zoom/2)':y='max((ih/2)-(ih/zoom/2)-ih*0.03*on/36,0)':d=1:s=1080x1920:fps=24,format=yuv420p[v1];\
[2:v]scale=2160:3840:flags=lanczos,zoompan=z='min(1.00+0.003333*on,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps=24,format=yuv420p[v2];\
[3:v]scale=2160:3840:flags=lanczos,zoompan=z='min(1.06+0.002778*on,1.16)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps=24,format=yuv420p[v3];\
[4:v]scale=2160:3840:flags=lanczos,zoompan=z='max(1.12-0.003333*on,1.00)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps=24,format=yuv420p[v4];\
[5:v]scale=2160:3840:flags=lanczos,zoompan=z='max(1.10-0.002778*on,1.00)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps=24,format=yuv420p[v5];\
[v0][v1]xfade=transition=fade:duration=0.3:offset=1.20[x1];\
[x1][v2]xfade=transition=fade:duration=0.3:offset=2.40[x2];\
[x2][v3]xfade=transition=fade:duration=0.3:offset=3.60[x3];\
[x3][v4]xfade=transition=fade:duration=0.3:offset=4.80[x4];\
[x4][v5]xfade=transition=fade:duration=0.3:offset=6.00[out]" \
 -map "[out]" -c:v libx264 -crf 18 -preset medium -pix_fmt yuv420p \
 -movflags +faststart out.mp4
```

`offset` 的规律：第一处 = 单张 − 溶解 = 1.20，之后每个 `offset` 加（单张 − 溶解）= 1.20。

## 命令二·补：后期题字（生成时一律不带字）

**铁律：出图不带字，题字是后期单独一步。** 干净原图必须留档，带字版另存。

理由三条：

1. **模型画字必糊。** 汉字笔画一多就糊成一团，位置也由它自己决定，压不压主体全看运气。
2. **字进了图就改不了。** 诗句要换、错一个字、想调字号，都得重出图（4 积分起）。字在后期，一秒改完。
3. **字会抢走画面的注意力。** 干净版才是主文件，带字版只是发布用的衍生件。

脚本在 `scripts/add_vertical_title.py`，两条用法：

```bash
# 单张
python3 scripts/add_vertical_title.py 图.png --line 独怜幽草涧边生 --out-dir 题字/

# 整组（TSV：文件名<TAB>诗句）
python3 scripts/add_vertical_title.py ~/Downloads/ --map map.tsv --out-dir 题字/
```

`map.tsv` 长这样：

```
滁州西涧-帧一-幽草.png	独怜幽草涧边生
滁州西涧-帧二-黄鹂.png	上有黄鹂深树鸣
滁州西涧-帧五-野渡无人.png	野渡无人
滁州西涧-帧六-舟自横v3.png	舟自横
```

竖版 1080×1920 的实测参数。**按天空带的高度分两档**，先量再定：

| 档 | 字身／字距 | 右／上 | 字列高度 | 用在 |
|---|---|---|---|---|
| **宽**（天空带 ≥ 550 px） | 70 ／ 78 | 58 ／ 70 | 七言约 546 px | 《滁州西涧》《悯农》 |
| **窄**（天空带 400–550 px） | 58 ／ 64 | 116 ／ 120 | 七言约 442 px | 《江南春》（B 支线天空只占上四分之一） |

其余固定：字体 `Kaiti.ttc` 的 **Kaiti SC Bold**（face 3，macOS 放在 `AssetsV2/com_apple_MobileAsset_Font*` 下，脚本自动搜）；描影黑 175 alpha ＋ 高斯模糊 7 px（窄档用 6 px），乌云、水面、亮天空三种底都读得清。

**为什么用粗体不用常规体**：常规楷体在深色云上会细得发飘，并排出图比过一次，粗体在同样字号下明显站得住。

**先量天空带，再决定字号。** 把成图缩到 300 px 宽看一眼：从顶端量到第一条会挡住字的实景（山脊、飞檐、花枝、旗），那段就是可用的天空带。七言单列在 70／78 时要 546 px，塞不进就降到 58／64（442 px）。

**不要为了题字去改出图。** 早先要求在提示词里"右上留空"，实测代价太大：会把天空、云、远景山都挤走，画面变空。现在的做法是**反过来**——先出好图，再看这帧有没有干净的天空带；有就配字，没有就不配。

**并非每帧都要配字。** 一句压两帧时可以只在其中一帧挂字；主体顶到画面顶端、或者花枝/飞檐本身就在那儿构图时，这帧直接留白不配，比硬塞一句更耐看。一组图里有字和没字混着，反而不闷。

**备选：七言拆双列。** 若天空带确实太矮又不想缩小字号，可拆两列（右列 4 字、左列 3 字）。《江南春》试过：右 110、上 130、列距 26、字身 66／字距 74，两列都在天空里。但双列会让一组图的字面节奏和别的诗不一样，**除非全组都用双列，否则优先降字号**。

**一句拆两帧时，两帧用同一行字。** 《滁州西涧》“春潮带雨晚来急”拆成帧三（雨落）与帧四（水急），两帧都挂这七个字——字不动、水在动，比每帧换一句更像那两条参考视频的做法。反过来，一句压成两截的（“野渡无人”＋“舟自横”），就分帧挂。

### 叠字命令：画面可以溶解，字不许跟着溶（同时禁用推拉）

字单独做一层透明 PNG（`scripts/add_vertical_title.py` 只烤图；要分层就自己用 PIL 出一张全透明画布的同参数字层），再用 `overlay` + `enable` 按时间窗叠上去。**换字点放在每个溶解的中点**，字就不会和上一句重叠：

```bash
# 六帧各 1.5 秒、溶解 0.3 秒 → 溶解区分别是 1.20-1.50、2.40-2.70、3.60-3.90、4.80-5.10、6.00-6.30
# 换字点取中点：1.35 / 2.55 / 3.75 / 4.95 / 6.15
ffmpeg -y -loop 1 -framerate 24 -t 1.5 -i in_01.png \
        -loop 1 -framerate 24 -t 1.5 -i in_02.png \
        -loop 1 -framerate 24 -t 1.5 -i in_03.png \
        -loop 1 -framerate 24 -t 1.5 -i in_04.png \
        -loop 1 -framerate 24 -t 1.5 -i in_05.png \
        -loop 1 -framerate 24 -t 1.5 -i in_06.png \
        -i t1.png -i t2.png -i t3.png -i t4.png -i t5.png -i t6.png \
 -filter_complex "\
[0:v]scale=1080:1920,fps=24,format=yuv420p[v0];[1:v]scale=1080:1920,fps=24,format=yuv420p[v1];\
[2:v]scale=1080:1920,fps=24,format=yuv420p[v2];[3:v]scale=1080:1920,fps=24,format=yuv420p[v3];\
[4:v]scale=1080:1920,fps=24,format=yuv420p[v4];[5:v]scale=1080:1920,fps=24,format=yuv420p[v5];\
[v0][v1]xfade=transition=fade:duration=0.3:offset=1.20[x1];\
[x1][v2]xfade=transition=fade:duration=0.3:offset=2.40[x2];\
[x2][v3]xfade=transition=fade:duration=0.3:offset=3.60[x3];\
[x3][v4]xfade=transition=fade:duration=0.3:offset=4.80[x4];\
[x4][v5]xfade=transition=fade:duration=0.3:offset=6.00[base];\
[base][6:v]overlay=0:0:enable='between(t,0,1.35)'[o1];\
[o1][7:v]overlay=0:0:enable='between(t,1.35,2.55)'[o2];\
[o2][8:v]overlay=0:0:enable='between(t,2.55,3.75)'[o3];\
[o3][9:v]overlay=0:0:enable='between(t,3.75,4.95)'[o4];\
[o4][10:v]overlay=0:0:enable='between(t,4.95,6.15)'[o5];\
[o5][11:v]overlay=0:0:enable='between(t,6.15,7.5)'[o6];\
[o6]tpad=stop_mode=clone:stop_duration=0.2,trim=0:7.5,setpts=N/24/TB[out]" \
 -map "[out]" -c:v libx264 -crf 18 -preset medium -pix_fmt yuv420p -r 24 \
 -movflags +faststart out.mp4
```

`tpad + trim + setpts` 那一串别省：`xfade` 链偶尔少一帧，靠它补齐到正好 180 帧（7.500 秒），否则音画差 40 毫秒。

**验收四查**：抽帧看字有没有压主体（船、人脸、岸桩）；字列末端是否越过天空带下沿；**1:1 抠出字块看笔画边缘**（放大过就会是毛边）；同段内两点画面差应接近 0（有推拉会明显大于 1）。

## 命令三：环境声

### 首选：iMovie 自带素材库（真素材，比合成噪声高一档）

macOS 上装了 iMovie 就有一整套音效，全是明文 `caf`/`mp3`，ffmpeg 直接读，**不花积分、不联网**：

```
/Applications/iMovie.app/Contents/Resources/iLife Sound Effects/<分类>/
/Applications/iMovie.app/Contents/Resources/iMovie Sound Effects/
```

实测 **513 个音频、288 MB**，14 类：

| 分类 | 条数 | 与本技能相关度 |
|---|---|---|
| Ambience | 14 | ★★★ 倾盆暴雨、闷雷滚滚、暴雨惊雷、电闪雷鸣、森林、森林之夜、丛林之声、洞穴滴水声、瀑布声、海涛拂岸声、独木舟划桨声、夜营 |
| Animals | 13 | ★★☆ 犬吠声、公鸡报晓、潜水鸟叫声、海鸥清啼、蟋蟀叫声、夜幕蛙鸣、绵羊咩咩声、奶牛哞哞声 |
| Foley | 27 | ★★☆ 拟音，农具、脚步、门轴、衣物摩擦 |
| People | 24 | ★★☆ 人群、市集、掌声、儿童 |
| iMovie 音效（另一套） | 95 | ★★☆ 猫头鹰咕咕声、淡水湖边、蟋蟀叫声、钟塔、警报声、脚步 |
| Stingers / Jingles | 53 / 200 | ★☆☆ 转场音与苹果自带配乐段落（Jingles 占 184 MB，最重） |
| Machines / Transportation / Sci-Fi / Textures / Sports / Booms / Work - Home | 13/17/17/13/8/7/12 | ☆ 与本技能基本无关，别硬套 |

**中文名有官方对照表**，不用猜：

```bash
# 二进制 plist → json，6999 条（key 规则：FX_IL_<分类>/<文件名去扩展名>、FX_IM_<文件名去扩展名>）
plutil -convert json -o /tmp/fx_zh.json \
 "/Applications/iMovie.app/Contents/Frameworks/Flexo.framework/Versions/A/Resources/zh_CN.lproj/FFLocalizable.strings"
```

导出成 `中文名_原名.caf` 并列一张 `MANIFEST.tsv`（分类／中文名／原名／时长／字节／路径）的脚本思路：遍历分类目录 → 按 key 查中文名 → `cp -p` 保留属性 → 逐条 `ffprobe` 取时长。2026-12-08 全量导出过一次，513 条无一缺中文名。

### 音量基准：宁低勿高（2026-12-09 定，往后再降一档）

环境声是**底噪**，不是配乐。手机上外放、地铁里戴耳机、平台转码各压一次，起点高一点就会糊住画面。

| 指标 | 目标 | 说明 |
|---|---|---|
| 整体 mean | **−25 到 −28 dB** | 三组实测：滁州西涧 −21.1（偏高，别照抄）、悯农 −25.6、江南春 −25.3 |
| 峰值 max | **≤ −6 dB** | 留 6 dB 余量给平台转码，`alimiter=limit=0.52` 差不多 |
| 层间差 | 3 到 6 dB | 主层与点缀层不要拉平，否则听不出主次 |
| 起落时间 | 涨 2 到 3 秒、落 1.5 到 2.5 秒 | 起落一陡就成开关声 |

调低这一步放在**最前面的 `volume` 系数**上，不要事后整条压——事后压会把包络的形状一起压平。想让整体再低 3 dB，就把主层系数乘 0.7，重新跑一遍包络。

### 六层法：一次搭完的落点表

《滁州西涧》（六帧 7.5 秒）的实际配法，可直接照抄改：

| 层 | 素材 | 文件内取段 | 时间轴落点 | 落在哪几帧 | 实测电平 |
|---|---|---|---|---|---|
| 雨 | 倾盆暴雨 `Hard Rain`（9.6s） | 1.0–8.5s | 0.6 秒起涨，4.6 秒后收 | 全程，帧三渐强 | 帧四 −20.1 dB |
| 鸟 | 森林 `Forest`（63.9s，自带鸟鸣） | 0.5–3.9s | 0.15–3.3s | **帧一、帧二** | 帧二 −20.4 dB |
| 流水 | 淡水湖边 `Water Lake`（30s） | 2.0–9.0s | 1.8 秒起涨，5 秒后落 | 帧三起铺底 | 帧三 −29.7 dB |
| 急流 | 瀑布声 `Big Waterfall`（14.5s） | 4.0–7.5s | 3.9–5.6s | **只在帧四** | −25.7 dB |
| 雷 | 闷雷滚滚 `Thunder Roll`（19.3s） | 2.0–8.0s | **3.3–5.8s** | 压着帧四 | −24.0 dB |
| 滴 | 洞穴滴水声 `Cave Water Drops`（34s） | 4.0–8.0s | 6.1s 起 | **帧六** | −34.3 dB |

三条经验：

1. **别让音效和画面同时“满”。** 雷和急流只在最响那一格出场，帧六只剩滴水，静才立得住。
2. **雨是全片的底，包络要长。** 涨用 2.9 秒、落用 2.4 秒，起落一陡就成了开关声。
3. **环境声只是底噪，别喧宾夺主。** 整体 mean 落在 −21 dB 左右、峰值 −6 dB 留余量即可。

命令（六输入，每层自带落点与包络）：

```bash
ffmpeg -y \
 -ss 1.0 -t 7.5 -i "Ambience/倾盆暴雨_Hard Rain.caf" \
 -ss 2.0 -t 6.0 -i "Ambience/闷雷滚滚_Thunder Roll.caf" \
 -ss 2.0 -t 7.0 -i "iMovie 音效/淡水湖边_Water Lake.mp3" \
 -ss 4.0 -t 3.5 -i "Ambience/瀑布声_Big Waterfall.caf" \
 -ss 0.5 -t 3.4 -i "Ambience/森林_Forest.caf" \
 -ss 4.0 -t 4.0 -i "Ambience/洞穴滴水声_Cave Water Drops.caf" \
 -filter_complex "\
[0:a]aformat=channel_layouts=stereo,volume='1.60*(0.32+0.68*clip((t-0.6)/2.9,0,1)-0.88*clip((t-4.6)/2.4,0,1))':eval=frame[rain];\
[1:a]aformat=channel_layouts=stereo,adelay=3300|3300,volume='0.60*clip((t-3.3)/1.0,0,1)*clip((5.8-t)/1.4,0,1)':eval=frame[thun];\
[2:a]aformat=channel_layouts=stereo,adelay=200|200,volume='2.20*(0.16+0.84*clip((t-1.8)/1.9,0,1)-0.65*clip((t-5.0)/2.0,0,1))':eval=frame[stream];\
[3:a]aformat=channel_layouts=stereo,adelay=3900|3900,volume='0.50*clip((t-3.9)/0.8,0,1)*clip((5.6-t)/1.1,0,1)':eval=frame[fall];\
[4:a]aformat=channel_layouts=stereo,adelay=150|150,volume='1.95*(0.62*clip(t/0.45,0,1)-0.62*clip((t-2.4)/0.9,0,1))':eval=frame[birds];\
[5:a]aformat=channel_layouts=stereo,adelay=6100|6100,volume='0.95*clip((t-6.1)/0.5,0,1)':eval=frame[drip];\
[rain][thun][stream][fall][birds][drip]amix=inputs=6:normalize=0:duration=longest,\
atrim=0:7.5,afade=t=in:st=0:d=0.3,afade=t=out:st=7.0:d=0.5,alimiter=limit=0.50:level=disabled[a]" \
 -map "[a]" -ar 44100 -c:a pcm_s16le mix.wav
```

注意 `adelay` 要写在 `volume` **前面**：包络里的 `t` 是整条时间轴的时间，先定位再套包络，表达式才不用改。

成品实测走向（编码后复测，确认没走形）：

```
t=0.2  -24.4 dB   帧一 幽草＋零星鸟叫
t=1.2  -19.5 dB   帧二 鸟在叫（鸟层最清楚）
t=2.6  -20.0 dB   帧三 雨密、水涨
t=3.6  -20.6 dB   　　 雷进来、急流起
t=4.4  -18.6 dB   帧四 最响：雨＋雷＋急流撞在一起
t=5.4  -25.0 dB   帧五 雨落下去，雷走远
t=6.4  -24.6 dB   帧六 只剩雨丝与滴水
t=7.1  -45.5 dB   　　 收干净
```

### 另外两组配方（四帧的短组）

**《江南春》晴转烟雨（4 帧 / 2 秒一张 / 7.1 秒）** —— 声音跟着天色走，鸟退雨进：

| 层 | 素材 | 落点 | 干什么 | 电平 |
|---|---|---|---|---|
| 鸟 | 森林 `Forest` | 0.15 秒起**最响**，往后一路收到几乎听不见 | 帧一“千里莺啼” | 帧二 −21.4 |
| 水 | 淡水湖边 `Water Lake` | 全程铺底，帧二、三最满 | 水村河汊 | 帧三 −22.4 |
| 桨 | 独木舟划桨声 `Canoe Paddle` | 1.8–3.8 秒 | 帧二那条船与河埠头的人气 | — |
| 雨 | 倾盆暴雨 `Hard Rain`（只留 0.55 系数） | 3.9 秒起，帧四最明显 | “烟雨”的雨，不是暴雨 | 帧四 −24.4 |

**《悯农》日景劳作（4 帧 / 2 秒一张 / 7.1 秒）** —— 干燥、无人声：

| 层 | 素材 | 落点 | 干什么 |
|---|---|---|---|
| 风与鸟 | 森林 `Forest` | 0.15 秒起，后段收 | 田里空气感＋远处鸟 |
| 风 | 洞穴风吹声 `Cave and Wind` | 全片，帧三压低 | 日头下那股干热的风 |
| 脚步 | 脚步声 `Footsteps` | 0.6–2.9 秒 | 前两帧踩泥、挪脚 |
| 添粥 | 倒酒声 `Bottle Pour`（压低） | 4.0–5.0 秒 | 帧三那一桌的碗筷感 |

两组都别加人声。写劳作、写闲逸的诗，环境声已经够，人声一进来，画面就退成背景。

**《江南春》的雨为什么要“压到极低”**：这套库里没有细雨单条——`暴雨惊雷` 太凶、`森林之夜` 没雨。做法是把 `倾盆暴雨` 的系数压到 0.55、混在湖水的底噪里，听感就是细雨落在水面。这是“用错素材、靠层级救回来”的典型，记下来比再找素材快。

### 库里的短板（要提前绕）

- **没有鸣禽单音。** Animals 里只有海鸥、潜水鸟、猫头鹰、蟋蟀、蛙鸣、犬吠；想要"黄鹂在深树里鸣"，就从 `森林` 或 `丛林之声` 里取一段压进去——树里听得见看不清，反倒比一只笼子里的鸟更贴"深树鸣"。
- **`电闪雷鸣 Thunder Clap` 慎用。** 一放惊雷，写雨的诗立刻变天气灾难片。写"晚来急"只用 `闷雷滚滚`。
- **Jingles 是苹果自带配乐段落，200 条 184 MB。** 能听能用，但风格是欧美预告片那一路，跟古风画面配不上，别当 BGM 首选。

### 备用：本地合成噪声（没有素材库时）

不联网、不花积分，三层噪声叠：白噪声 `highpass=900,lowpass=7500` 做雨丝；褐噪声 `lowpass=420,highpass=70` 做水势；粉噪声 `lowpass=200,highpass=40` 做山谷底噪。包络写法与上面一致（`volume` 的帧级表达式 + `eval=frame`）。

```bash
ffmpeg -y -filter_complex "\
anoisesrc=color=white:sample_rate=44100:duration=7.5:amplitude=0.35,highpass=f=900,lowpass=f=7500,\
volume='0.30+0.55*clip((t-1.2)/2.8,0,1)-0.55*clip((t-5.0)/2.2,0,1)':eval=frame[rain];\
anoisesrc=color=brown:sample_rate=44100:duration=7.5:amplitude=0.55,lowpass=f=420,highpass=f=70,\
volume='0.08+0.92*clip((t-3.6)/1.1,0,1)*clip((6.7-t)/1.3,0,1)':eval=frame[water];\
anoisesrc=color=pink:sample_rate=44100:duration=7.5:amplitude=0.25,lowpass=f=200,highpass=f=40,\
volume='0.12':eval=frame[rumble];\
[rain][water][rumble]amix=inputs=3:normalize=0,afade=t=in:st=0:d=0.5,afade=t=out:st=6.8:d=0.7,\
alimiter=limit=0.85[a]" -map "[a]" -c:a pcm_s16le rain.wav
```

合成噪声电平飘、层次薄，能用但明显不如素材库。有素材库就别用这条。

### 逐层验收（solo 一遍，别只看总电平）

总电平对不代表每层都在。把每层单独渲染再测它该响的那一刻：

```bash
solo() { n="$1"; inp="$2"; ss="$3"; t="$4"; at="$5"; win="$6"; expr="$7"
  ffmpeg -y -ss "$ss" -t "$t" -i "$inp" \
   -af "aformat=channel_layouts=stereo,adelay=${at}|${at},volume='$expr':eval=frame,atrim=0:7.5" \
   -ar 44100 -c:a pcm_s16le "/tmp/solo_$n.wav" >/dev/null 2>&1
  printf "%-8s %ss 处 %s\n" "$n" "$win" \
   "$(ffmpeg -hide_banner -ss $win -t 0.5 -i "/tmp/solo_$n.wav" -af volumedetect -f null - 2>&1 | grep mean_volume | sed 's/.*mean_volume: //')"
}
solo 雨 "Ambience/倾盆暴雨_Hard Rain.caf" 1.0 7.5 0 4.4 '1.60*(0.32+0.68*clip((t-0.6)/2.9,0,1)-0.88*clip((t-4.6)/2.4,0,1))'
solo 鸟叫 "Ambience/森林_Forest.caf" 0.5 3.4 150 1.2 '1.95*(0.62*clip(t/0.45,0,1)-0.62*clip((t-2.4)/0.9,0,1))'
```

《滁州西涧》六层的 solo 实测：雨 −20.1、雷 −24.0、流水 −29.7、急流 −25.7、鸟叫 −20.4、滴水 −34.3 dB。层与层相差 3 到 6 dB 是正常的；某一层测出来比这低十几 dB，就是包络写漏了或素材取段取错。

## 命令四：内嵌封面

封面＝末帧。先从视频抽一张给平台用，再把同一张嵌进 mp4：

```bash
# 给平台上传用的无损封面（更好的做法是直接用末帧那张原图 PNG，不经编码）
ffmpeg -y -sseof -0.04 -i out.mp4 -update 1 -q:v 1 cover.png

# 嵌进 mp4：index=1 那条会带 DISPOSITION:attached_pic=1
ffmpeg -y -i out.mp4 -i rain.wav -i cover.png \
 -map 0:v:0 -map 1:a:0 -map 2:v:0 \
 -c:v:0 copy -af "volume=3dB,alimiter=limit=0.52:level=disabled" \
 -c:a aac -b:a 192k -ar 44100 -c:v:1 mjpeg -q:v 2 \
 -disposition:v:1 attached_pic -t 7.5 -movflags +faststart final.mp4
```

## 六个坑（都是踩过的）

**一、concat 的 `duration` 会多吃时长。** 六张写 1 秒，实测出 4.000 秒／96 帧。改用逐图 `-loop 1 -t` 再 concat，帧数才对得上（72 帧 = 3.000 秒）。

**二、`zoompan` 带平移时，末帧会被 clamp 到 0。** 给末镜加了一点下压漂移（`y` 随帧递增），缩到 1.0 时 `y` 上限是 0，整幅画面往上跳，**底部被切掉**——《滁州西涧》那一次正好把岸边系缆绳的矮木桩推出画面，等于删了"无人但有迹"的物证。末镜一律不做平移，只推拉。

**三、AAC 峰值会溢出。** `alimiter=limit=0.79`（约 −2 dB）编码后实测 `max_volume: -0.0 dB`，已经贴顶。留余量要限到 0.52（约 −5.7 dB），成品实测 max −5.5 dB 才安全。

**四、`volume` 写包络必须带 `eval=frame`。** 不带就按一次算，整条音轨变成单值。

**五、推拉会把字挤糊。** 字烤进图里再交给 `zoompan` 缩放，等于对文字重采样，笔画边缘发毛、缩略图读不出。带字版要么完全静止，要么图与字分两层、只推拉画面层；换字点还要落在溶解中点，否则两句字会叠在一起。

**六、`attached_pic` 大多数平台不读。** 公众号、视频号、抖音、小红书上传时都让你单独传封面图。内嵌只让 Finder 与播放器有缩略图，真正会被用上的是那张单独导出的 PNG。

## 验收（成品出来必查）

```bash
# 1. 帧数必须 = 时长 × fps
ffprobe -v error -show_entries format=duration -show_entries stream=r_frame_rate,nb_frames \
 -of default=noprint_wrappers=1 final.mp4

# 2. 封面流在不在
ffprobe -v error -show_entries stream=index,codec_type,codec_name:stream_disposition=attached_pic \
 -of default=noprint_wrappers=1 final.mp4

# 3. 声画是否同长、电平走向对不对
for s in 0.2 1.5 3.0 4.4 5.8 7.0; do
  ffmpeg -hide_banner -ss $s -t 0.6 -i final.mp4 -af volumedetect -f null - 2>&1 | grep mean_volume
done

# 4. 抽几帧看溶解有没有穿帮（每处溶解中点抽一张）
for t in 1.35 2.55 3.75 4.95 6.15; do
  ffmpeg -y -ss $t -i final.mp4 -frames:v 1 -vf scale=320:-1 /tmp/chk_$t.png
done
```

五条数字全对才算完：帧数对得上、`attached_pic=1` 在、整体电平走向符合情绪、**每一层 solo 出来都在它该响的地方**（见命令三的逐层验收）、溶解处没有半张脸的穿帮。

## 如果用户坚持要念白

念白不是不能加，是**画面得按句子重排**，不能按每张等长。

七言一句念出来约 2.2 到 2.5 秒（即梦 Seed TTS 3.0 实测：《滁州西涧》四句 2.30 / 2.48 / 2.30 / 2.12 秒，每句 2 积分）。重排方法：

1. 一句对应一帧的（如帧一、帧二），该帧时长 = 该句音频长度。
2. 一句拆成两帧的（如"晚来急"拆"水涨"与"水急"），按 45/55 分，让最动的那格拿大头。
3. 句与句之间留 0.35 秒气口，片头 0.5 秒、片尾 0.9 秒。
4. 溶解会吃掉 0.3 秒，所以每段渲染时长要写 **可见时长 + 0.3**，否则画面会比声音跑得快。

音轨按 `adelay` 定位，各句起点算准了再 `amix`：

```bash
ffmpeg -y -i l1.mp3 -i l2.mp3 -i l3.mp3 -i l4.mp3 -filter_complex "\
[0:a]adelay=500|500[a0];[1:a]adelay=3149|3149[a1];\
[2:a]adelay=5981|5981[a2];[3:a]adelay=8630|8630[a3];\
[a0][a1][a2][a3]amix=inputs=4:normalize=0,apad=pad_dur=1.3[a]" -map "[a]" narr.wav
```

## 另一条路：真生成视频

即梦 CLI 支持视频节点（`node create video`），三种模式：`t2v` 文生视频、`first_last_frame` 首尾帧、`m2v` 多模态参考（最多 7 到 12 张图）。列模型用 `dreamina-canvas model ls --type video`，本机可调 57 条（Seedance 2.5/2.0、Vidu Q4、Wan 3.0 等），时长 4 到 45 秒视模型，分辨率 720P 到 4K。

用它做我们这种图的注意两点：

- **画风守不住就别走这条路。** 线稿水彩的细线在视频模型里很容易被抹成软笔触，先做一镜验证（4 积分起），守不住立刻退回图片序列。
- **`first_last_frame` 最适合我们**：拿已出的单帧当首帧，只让雨落、水涨、船轻晃，别让它自己重新构图。

时间轴拼接也用即梦自己的：`node create timeline --clip <id>,duration=3000`，不必绕第三方剪辑。
