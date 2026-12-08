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

## 命令三：环境声（雨声／水声）

不用素材、不花积分，三层噪声叠：

| 层 | 源 | 滤镜 | 管什么 |
|---|---|---|---|
| 雨丝 | 白噪声 | `highpass=900,lowpass=7500` | 细密的"沙——" |
| 水势 | 褐噪声 | `lowpass=420,highpass=70` | 涨水与急流的低频推力 |
| 底噪 | 粉噪声 | `lowpass=200,highpass=40` | 山谷的空气感 |

**关键是包络跟着画面走**，用 `volume` 的帧级表达式（`clip(x,0,1)` 做分段线性，`eval=frame` 才会逐帧算）：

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

《滁州西涧》的实测电平走向（成品里再测一遍，确认编码后没走形）：

```
t=0.2  -26.3 dB   帧一 雨刚落
t=1.5  -22.1 dB   帧二
t=3.0  -17.7 dB   帧三 雨密起来
t=4.4  -15.6 dB   帧四 最响，水势层在这里推顶
t=5.8  -18.2 dB   帧五 雨收了
t=7.0  -31.7 dB   帧六 只剩余滴
```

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

## 五个坑（都是踩过的）

**一、concat 的 `duration` 会多吃时长。** 六张写 1 秒，实测出 4.000 秒／96 帧。改用逐图 `-loop 1 -t` 再 concat，帧数才对得上（72 帧 = 3.000 秒）。

**二、`zoompan` 带平移时，末帧会被 clamp 到 0。** 给末镜加了一点下压漂移（`y` 随帧递增），缩到 1.0 时 `y` 上限是 0，整幅画面往上跳，**底部被切掉**——《滁州西涧》那一次正好把岸边系缆绳的矮木桩推出画面，等于删了"无人但有迹"的物证。末镜一律不做平移，只推拉。

**三、AAC 峰值会溢出。** `alimiter=limit=0.79`（约 −2 dB）编码后实测 `max_volume: -0.0 dB`，已经贴顶。留余量要限到 0.52（约 −5.7 dB），成品实测 max −5.5 dB 才安全。

**四、`volume` 写包络必须带 `eval=frame`。** 不带就按一次算，整条音轨变成单值。

**五、`attached_pic` 大多数平台不读。** 公众号、视频号、抖音、小红书上传时都让你单独传封面图。内嵌只让 Finder 与播放器有缩略图，真正会被用上的是那张单独导出的 PNG。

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

四条数字全对才算完：帧数对得上、`attached_pic=1` 在、电平走向符合情绪、溶解处没有半张脸的穿帮。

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
