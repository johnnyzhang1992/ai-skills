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

### 段落不等长时怎么算总长（最容易卡住的地方）

`xfade` 有一条容易被忽略的性质：**输出总长 = offset + 后一段时长**，不是两段相加。也就是说前一段超出 offset 的尾巴会被丢掉。

所以"想要成片正好 N 秒"不能按各段相加去分配，要反过来推：

```python
T = 27.0                        # 目标成片时长
trans = [0.5, 0.4, 0.4, 0.4]    # 各处溶解时长
need = T + sum(trans)           # 五段素材加起来要这么长
title = 6.0                     # 标题屏（要放得下题目朗读）
four = (need - title) / 4       # 四段各多长
```

offset 则按“累计已显示时长 − 本节溶解”逐段推：

```python
cum, offs = segs[0], []
for i, t in enumerate(trans):
    off = cum - t
    offs.append(round(off, 3))
    cum = off + segs[i+1]
```

按这套算出来的 27.0 秒，实际会得 27.08（帧取整），误差在 0.1 秒内属正常。

**另一条坑：`concat` 出来的流时间基是 1/1000000，视频是 1/24，`xfade` 会直接报 `timebase do not match`。** 每个进 `xfade` 的分支都要显式加 `settb=1/24`：

```
[bg][tt]overlay=0:0:shortest=0,settb=1/24,fps=24[t0];
```

**`zoompan` 的 `d` 必须等于输出帧数**（如 6 秒 × 24 fps 就写 `d=144`），写 `d=1` 只出 1 帧；但若要做逐帧变化的缩放，`d=1` 时 `on`／`in` 又不递增——这种情况别用 `zoompan`，直接按上文 Python 逐帧裁切生成序列。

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

# 标题屏两列（右列题目、左列朝代作者）
python3 scripts/add_vertical_title.py 标题底图.png --line 西南行却寄相送者 --sub "唐·李商隐" --out-dir 题字/
```

`map.tsv` 长这样：

```
滁州西涧-帧一-幽草.png	独怜幽草涧边生
滁州西涧-帧二-黄鹂.png	上有黄鹂深树鸣
滁州西涧-帧五-野渡无人.png	野渡无人
滁州西涧-帧六-舟自横v3.png	舟自横
```

竖版 1080×1920 的实测参数。**分正文与封面两套，位置都钉死**：

| 用途 | 字身／字距 | 右／上 | 末字底 | 用在 |
|---|---|---|---|---|
| **正文**（七言一句） | **80 ／ 88** | **140 ／ 250** | 858（占高 44.7%） | 《西南行》四句，已定稿 |
| **封面标题**（八言两列） | **108 ／ 116** | **190 ／ 200** | 1149（占高 59.9%） | 《西南行却寄相送者》，已定稿 |

**这两套是最终定稿，以后直接照用。** 正文 80 号是七言在 1080 宽下的舒适上限，再大末字就会压到人物或地平线；封面 108 号是八言标题的极限，试过 104／108／112 三档，104 的末字正卡在山坡线上不好看，112 扎进雪地，108 落在雪地上但接触面小，最平衡。

脚本里对应两个开关：正文用默认参数，封面加 `--cover`（自动切到 108／116、右 190 顶 200、左列 62 号、列距 100、顶低 56）。

**右边 140、上 250 是手机端实测后的定稿，不是拍脑袋的数。** 早先的 58／70 在电脑上看没问题，投到手机上两条边都被吃掉：

- **右边 56 px 太贴边。** 视频号右侧有“分享／赞／弹”一列按钮，实测压在画面右侧约 8% 的位置。字列右边缘到画面右边**至少留 130 px**（占宽 12%），140 是安全值。判断标准不是"看着不挤"，而是"最右那笔到画面右边 ≥130 px"，用差异 bbox 量最准。
- **顶上 70 px 太高。** 手机屏上下各有状态栏和互动栏，压在顶端的字读着要抬头。**顶部下移到 280 px**（画面高度 14.6%），七言末字底落在 812 px、占高 42%，视觉上在"上部偏中"，这是竖屏最舒服的位置。

其余固定：字体 `Kaiti.ttc` 的 **Kaiti SC Bold**（face 3，macOS 放在 `AssetsV2/com_apple_MobileAsset_Font*` 下，脚本自动搜）；描影黑 175 alpha ＋ 高斯模糊 7 px（窄档用 6 px），乌云、水面、亮天空三种底都读得清。

**位置必须全片统一，不能逐帧挪。** 早先遇到某帧压在深色窗棂上，做法是单独把那一帧的字挪开——结果是五屏的字不在一条竖线上，播放时字幕会左右跳。正确做法是**坐标钉死，用底衬解决可读性**：深色区域加一层淡暗底衬（`rounded_rectangle` 填 58–78 alpha，高斯模糊 24 px，颜色 `(20,24,28)`），只覆盖字列周围一圈，位置一格不动。判断要不要底衬，量字区的灰度均值：**均值 <100（深色）或 >190（亮白）都需要处理**，前者加暗底衬，后者加深描影（alpha 提到 195–200）。《西南行》帧三均值 82、帧四 174，两帧都加了。

**为什么用粗体不用常规体**：常规楷体在深色云上会细得发飘，并排出图比过一次，粗体在同样字号下明显站得住。

**先量天空带，再决定字号。** 把成图缩到 300 px 宽看一眼：从顶端量到第一条会挡住字的实景（山脊、飞檐、花枝、旗），那段就是可用的天空带。七言单列在 70／78 时要 546 px，塞不进就降到 58／64（442 px）。

**不要为了题字去改出图。** 早先要求在提示词里"右上留空"，实测代价太大：会把天空、云、远景山都挤走，画面变空。现在的做法是**反过来**——先出好图，再看这帧有没有干净的天空带；有就配字，没有就不配。

**并非每帧都要配字。** 一句压两帧时可以只在其中一帧挂字；主体顶到画面顶端、或者花枝/飞檐本身就在那儿构图时，这帧直接留白不配，比硬塞一句更耐看。一组图里有字和没字混着，反而不闷。

**备选：七言拆双列。** 若天空带确实太矮又不想缩小字号，可拆两列（右列 4 字、左列 3 字）。《江南春》试过：右 110、上 130、列距 26、字身 66／字距 74，两列都在天空里。但双列会让一组图的字面节奏和别的诗不一样，**除非全组都用双列，否则优先降字号**。

### 标题屏：题目和作者分两列竖排

**诗的题目比诗句长得多，单列会把画面占满。** 《西南行却寄相送者》八个字加作者，单列从顶排下去要 1000 px 以上，盖住大半幅画。做法是**拆成两列：右列题目，左列朝代作者**。

| 列 | 内容 | 字身／字距 | 位置 |
|---|---|---|---|
| 右列 | 题目（如“西南行却寄相送者”） | **108 ／ 116** | 右 190、顶 200 |
| 左列 | 朝代·作者（如“唐·李商隐”） | **62 ／ 68** | 右 406（＝190＋108＋100）、顶 256 |

**两列水平间距 100 px**（即左列 `right` 比右列多 108＋100＝208）。早先 68 号字时用 55 就够，字放大到 108 后间距必须跟着放到 100，否则大字会压住小字。作者列**顶部比题目列低 56 px**，字号小一号、颜色略淡，主次一眼分明。

**封面标题屏这套参数是定稿，以后直接用 `--cover`：**

```bash
python3 scripts/add_vertical_title.py 标题底图.png --line 西南行却寄相送者 --sub "唐·李商隐" --cover --out-dir 题字/
```

题目列和正文列的**右边距不必一致**（封面 190，正文 140），因为封面字号大得多、要更多避让；但两者顶边距都留足了状态栏空间。

**字号上限的算法**：竖排 N 字，末字底 ＝ 顶部 ＋ 字距 ×（N−1）＋ 字号。1080×1920 竖屏里这个值不要超过 **1150（占高 60%）**，再往下就压到地平线或主体。八言 108 号得 1149，正好卡在上限。

**标题屏的推拉要反过来做。** 早先给标题屏加了 1.00→1.10 的推近，接第一段视频时画面尺度突变，看着像跳了一下。正确做法是**反向拉远 1.10→1.00**：标题屏开头略微放大，结尾正好退回到第一段视频的首帧尺寸，溶解过去尺度连续。实测这帧的边缘锐度会从 12.7 一路降到 7.9（第一段的首帧值），两侧差 0 才算接上。

`zoompan` 做反向缩放不可靠（`d=1` 时表达式里 `on`／`in` 不递增，`d=帧数` 又只输出一帧；`crop` 里 `n` 对 `-loop 1` 的静态图同样不递增）。**可靠做法是用 Python 逐帧裁切生成缩放序列**：

```python
src = Image.open('标题底图.png')
N = 132                      # 5.5 秒 × 24 fps，正好走到溶解起点
for i in range(N):
    s = 1.10 - 0.10 * i / (N - 1)      # 1.10 线性退到 1.00
    cw, ch = int(W / s), int(H / s)
    x, y = (W - cw) // 2, (H - ch) // 2
    src.crop((x, y, x + cw, y + ch)).resize((W, H), Image.LANCZOS).save(f'f{i:03d}.png')
```

再用 `-framerate 24 -start_number 0 -i f%03d.png` 读入。**帧数要等于溶解起点乘以帧率**，多给会被 `xfade` 截掉，末尾就退不到原尺寸。

**一句拆两帧时，两帧用同一行字。** 《滁州西涧》“春潮带雨晚来急”拆成帧三（雨落）与帧四（水急），两帧都挂这七个字——字不动、水在动，比每帧换一句更像那两条参考视频的做法。反过来，一句压成两截的（“野渡无人”＋“舟自横”），就分帧挂。

### 叠字命令：画面可以溶解，字不许跟着溶（同时禁用推拉）

**字层必须是带透明通道的 PNG，这是最容易致命的一条。** 把“带字的整张图”直接 overlayer 到视频上，等于用一张静态整图盖住画面——字是有了，但四段视频全变成静止画面，而且从成品上看不出来，只有抽两帧比像素才露馅（实测该动的段变化像素 0.0%，原片同段 66%）。

正确做法是**只把字抠出来做一层透明 PNG**：

```python
from PIL import Image, ImageChops
a = Image.open('帧一-原图.png').convert('RGB')        # 干净原图
b = Image.open('帧一-题字.png').convert('RGB')        # 带字版
alpha = ImageChops.difference(a, b).convert('L').point(lambda p: 255 if p > 8 else 0)
r, g, bb = b.split()
Image.merge('RGBA', (r, g, bb, alpha)).save('字层-帧一.png')
```

这样字层只有笔画和描影处不透明，其余全透明，`overlay` 上去画面照常运动。**另外不要给字层加 `-loop 1 -framerate 24`**，直接把单帧当输入配 `overlay=shortest=0` 即可；循环成帧序列反而会和 60 fps 的视频错帧。

字层做好后，再用 `overlay` + `enable` 按时间窗叠上去。**换字点放在每个溶解的中点**，字就不会和上一句重叠：

```bash
# 六帧各 1.5 秒、溶解 0.3 秒 → 溶解区分别是 1.20-1.50、2.40-2.70、3.60-3.90、4.80-5.10、6.00-6.30
# 换字点取中点：1.35 / 2.55 / 3.75 / 4.95 / 6.15
ffmpeg -y -loop 1 -framerate 24 -t 1.5 -i in_01.png \
        -loop 1 -framerate 24 -t 1.5 -i in_02.png \
        -loop 1 -framerate 24 -t 1.5 -i in_03.png \
        -loop 1 -framerate 24 -t 1.5 -i in_04.png \
        -loop 1 -framerate 24 -t 1.5 -i in_05.png \
        -loop 1 -framerate 24 -t 1.5 -i in_06.png \
        -i 字层-帧一.png -i 字层-帧二.png -i 字层-帧三.png -i 字层-帧四.png -i 字层-帧五.png -i 字层-帧六.png \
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

### 出片必跑：运动检测

**成片看着有字幕、有声音，不等于画面在动。** 叠字那一步一旦用了不透明的整图，整片就静了，肉眼在手机小屏上极难发现。每次出片都要跑这一条：

```bash
# 从每段取两个相隔 1.5-2 秒的帧，比差异像素占比
ffmpeg -y -ss 7  -i 成片.mp4 -frames:v 1 a.png
ffmpeg -y -ss 9  -i 成片.mp4 -frames:v 1 b.png
python3 -c "
from PIL import Image, ImageChops
a=Image.open('a.png').convert('L'); b=Image.open('b.png').convert('L')
px=list(ImageChops.difference(a,b).getdata())
print(sum(1 for p in px if p>8)/len(px))
"
# 变化像素 <3% 就是静止画面，必须查
```

判据：**图生视频的四段，段内两点变化像素应在 45%–75%**（实测《西南行》四段 62/67/47/55）。低于 3% 一定是画面被盖死了，回去查是不是叠了不透明图层。

同一招也能验题字：算“带字图 − 原图”的差异 bbox，直接读出字列的实际 x 范围，确认右边距够不够、五屏有没有对齐——比在视频里找白色像素可靠（雪地、云层会把亮度搜出来）。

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

**`amix` 加 `duration=longest` 不会补到目标时长**，最后一句读完就截了。要凑满全片长度必须接 `apad` 再 `atrim`：

```bash
...amix=inputs=5:normalize=0:duration=longest,apad,atrim=0:28.583[a]
```

### 出音前必查三件事

**一、多音字。** TTS 按字面读音念，不看上下文，古诗词里踩坑率极高。出音前必须逐字过一遍：

| 字 | 诗中常读 | 误读 | 例 |
|---|---|---|---|
| 朝 | zhāo（明晨） | cháo（朝代） | 明朝惊破还乡梦 |
| 还 | huán（归还） | hái（还有） | 每依北斗望京华／还乡 |
| 斜 | xié | xiá（叶韵） | 远上寒山石径斜 |
| 骑 | qí | jì | 千骑拥高牙 |
| 长 | cháng | zhǎng | 长河落日圆 |
| 重 | chóng（层层） | zhòng | 重湖叠巘 |
| 见 | jiàn | xiàn（现） | 风吹草低见牛羊 |
| 衰 | shuāi | cuī | 乡音无改鬓毛衰 |
| 行 | xíng | háng（行列） | 行到水穷处 |

**改法：用同音字替换，不要用括号注音。** 写 `明朝(chao)` 实测无效——音频从 3.38 秒变成 5.17 秒，拼音被当内容念出来或者产生长停顿。改成 `明招` 就一定能读 zhāo，TTS 不需要理解上下文。

**二、语速 uniformity。** 同一首里各句的每字时长要拉齐，否则听着一句赶一句缓。实测《西南行》四句每字 0.448／0.376／0.454／0.319 秒，末句快了近三成，末句本该最慢收尾，节奏就断了。判据：**各句每字时长差控制在 0.05 秒以内**。

拉慢的办法是**断句让模型自己拉开**，不是硬压倍速：

| 做法 | 效果 |
|---|---|
| 加逗号“定是陈仓碧野鸡，” | 1.73 → 1.84 秒，几乎无效 |
| 断句“定是，陈仓，碧野鸡” | 1.73 → 3.08 秒，有效 |
| 倍速压到 0.55 | 声音变形，不可用 |
| 断句后再 `atempo=0.75` | 3.49 秒，自然 |

`atempo` 是保音高的变速，0.75 是安全下限，**低于 0.7 开始有金属感**。0.65 用户直接判定"变形了"。

**三、电平对齐。** 新生成的句子必须压到和原轨同等响度，否则听感像换了个人。实测原版 −15.0 dB／峰值 −4.9，同 voice-id 重生的新版 −11.5／−0.9，差 3.5 dB，用户第一反应是"是不是换了音色"——频谱比对确认是同一副嗓子，纯粹响度差导致听感偏移。

统一做法：每段 `volume=-4dB` 后过一遍，目标 **均值 −15 dB 上下、峰值不低于 −4 dB**。改完再比一次频谱，确认音色没动。

### 单句替换流程

用户指出某一句读错或语速不对时，只换那一句，画面和其余句子都不动：

1. 重新生成该句，文本用同音字消歧或断句控速。
2. 裁首尾静音：`silenceremove=start_periods=1:start_duration=0.05:start_threshold=-45dB,areverse,...`（正反各一次）。
3. 对齐到原句电平，`atempo` 调到与同片其他句每字时长一致。
4. 重做整条音轨（起止时间轴不变），重新 `amix` 环境声，用同一份无声视频重新封装。
5. **验一下真的换进去了**：取该句时段做频谱图与旧版对比，差异均值 >3 才算换了（同一段同一音频应该接近 0）。

## 另一条路：真生成视频

即梦 CLI 支持视频节点（`node create video`），三种模式：`t2v` 文生视频、`first_last_frame` 首尾帧、`m2v` 多模态参考（最多 7 到 12 张图）。列模型用 `dreamina-canvas model ls --type video`，本机可调 57 条（Seedance 2.5/2.0、Vidu Q4、Wan 3.0 等），时长 4 到 45 秒视模型，分辨率 720P 到 4K。

用它做我们这种图的注意两点：

- **画风守不住就别走这条路。** 线稿水彩的细线在视频模型里很容易被抹成软笔触，先做一镜验证（4 积分起），守不住立刻退回图片序列。
- **`first_last_frame` 最适合我们**：拿已出的单帧当首帧，只让雨落、水涨、船轻晃，别让它自己重新构图。

时间轴拼接也用即梦自己的：`node create timeline --clip <id>,duration=3000`，不必绕第三方剪辑。
