#!/usr/bin/env python3
"""storyboard.yaml → 竖屏成片。**骨架：时间轴可用，渲染未实现。**

已实现且经过验证的只有 `compute_timeline()` —— 时间轴数学。它在《冬晚对雪忆胡居士家》
的 build.sh 上反推验证过（segs=[3.5,4.87,4.58,4.65,4.61]、trans=0.3 → 切点
3.35/7.92/12.2/16.55、总长 21.01，与成片完全吻合）。

渲染部分等 `references/open-questions.md` 里三块定完再写：画幅决定缩放链，
字幕决定叠层方式，配音决定段时长来源。现在写会把参数钉死在错误的假设上。
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.exit("需要 PyYAML：pip install PyYAML")


# ---------- 已定：时间轴数学 ----------

def compute_timeline(visible, trans):
    """每镜「完整可见时长」+ 溶解时长 → 段长、xfade offset、可见边界、总长。

    xfade 的性质：输出总长 = offset + 后一段时长，前一段超出 offset 的尾巴被丢掉。
    要让第 k 镜正好完整可见 v_k 秒，段长必须比可见时长多出一截去喂溶解重叠：

        segs[0]     = v_0 + trans/2
        segs[k]     = v_k + trans          (0 < k < n-1)
        segs[n-1]   = v_{n-1}              (末段不再加，靠 trim 收)

    由此 offset_0 = segs[0] - trans = v_0 - trans/2，即溶解**中点**落在 v_0 上——
    这正是字幕换点该在的位置：字翻过去的瞬间，画面刚好换完一半。
    """
    n = len(visible)
    if n == 0:
        return {"segs": [], "offsets": [], "bounds": [0.0], "total": 0.0}
    if n == 1:
        return {"segs": [round(visible[0], 3)], "offsets": [],
                "bounds": [0.0, round(visible[0], 3)], "total": round(visible[0], 3)}

    segs = [visible[0] + trans / 2]
    segs += [v + trans for v in visible[1:n - 1]]
    segs.append(visible[n - 1])
    segs = [round(s, 3) for s in segs]

    offsets, cum = [], segs[0]
    for k in range(1, n):
        off = round(cum - trans, 3)
        offsets.append(off)
        cum = off + segs[k]

    bounds = [0.0] + [round(o + trans / 2, 3) for o in offsets]
    total = round(offsets[-1] + segs[-1], 3)
    bounds.append(total)
    return {"segs": segs, "offsets": offsets, "bounds": bounds, "total": total}


def probe(path):
    """ffprobe 取真实时长。旁白一旦生成，段时长必须以它为准，不用估算。"""
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", path], capture_output=True, text=True)
    return round(float(r.stdout.strip()), 3)


def items(story):
    """标题屏 + 正文镜 + 收束屏，归一成同一种条目。成片是这三段拼起来的，
    只算 shots 会把头尾两屏丢掉。"""
    out = []
    if story.get("title"):
        t = dict(story["title"]); t.setdefault("id", "title"); t.setdefault("card", True)
        out.append(t)
    out += [dict(s) for s in story.get("shots", [])]
    if story.get("end"):
        e = story["end"]
        # end 可以是单个 dict，也可以是列表（多张尾卡：纪年卡 → 作品卡）
        for k, one in enumerate(e if isinstance(e, list) else [e]):
            d = dict(one)
            d.setdefault("id", "end" if k == 0 else f"end{k+1}")
            d.setdefault("card", True)
            out.append(d)
    return out


def visible_from_timings(tj, its):
    """整段生成模式：时长直接取对齐表，不再逐句估。

    对齐表由 align_shots.py 在**加完 atempo 的音轨**上产出，
    所以这里读到的就是成片口径，不要再乘倍速。
    """
    seg = {x["shot"]: x for x in tj["shots"]}
    # 段长 = 到下一个切换点的距离，不是语音段自身长度——
    # 后者会把镜间气口丢掉，视频就比音频短一截，-shortest 再把结尾切掉。
    starts = [x["start"] for x in tj["shots"]] + [tj["duration"]]
    out = []
    for i, it in enumerate(its):
        k = it["id"]
        if k in seg:
            j = next(n for n, x in enumerate(tj["shots"]) if x["shot"] == k)
            out.append(round(starts[j + 1] - starts[j], 3))
        elif it.get("hold"):
            out.append(float(it["hold"]))
        else:
            out.append(5.0)
    return out


def visible_from(story, lead=0.30, tail=0.55, blank=5.0):
    """每镜完整可见时长。

    优先级：实测音频 > 显式 hold > 按旁白字数估 > 空白占位（流程是画面→稿→音，
    分镜刚生出来时 narration 就是空的，此时不能用字数估，否则算出 1 秒多的假排期）。
    """
    out = []
    for item in items(story):
        audio = os.path.join(story.get("_narr_dir", "narr"), f"{item['id']}.mp3")
        narr = (item.get("narration") or "").strip()
        if os.path.exists(audio):
            out.append(round(lead + probe(audio) + tail, 3))
        elif item.get("hold"):
            out.append(float(item["hold"]))
        elif narr:
            out.append(round(lead + len(narr) * 0.40 + tail, 3))
        else:
            out.append(blank)
    return out


def plan(story, trans=0.4, timings=None):
    if timings:
        v = visible_from_timings(timings, items(story))
    else:
        v = visible_from(story)
    t = compute_timeline(v, trans)
    t["visible"] = v
    return t


# ---------- 未定：渲染 ----------

def seg_filter(i, dur, zoom, fps, trans, draft=False):
    """单镜的滤镜链：3× 上采样消 zoompan 取整顿挫，再缩回 1080×1920。"""
    n = max(2, int(round(dur * fps)))
    if zoom == "none":
        amp, start, end = 0.0, 1.0, 1.0
    elif zoom == "out":
        start, end = 1.10, 1.00
        amp = end - start
    else:
        start, end = 1.00, 1.06
        amp = end - start
    step = amp / (n - 1) if n > 1 else 0
    if zoom == "none":
        z = "1.0"
    elif zoom == "out":
        z = f"max({start:.6f}+({step:.8f})*on,{end:.6f})"
    else:
        z = f"min({start:.6f}+({step:.8f})*on,{end:.6f})"
    if draft:
        # 草稿：不 3× 上采样、推拉退化成定倍。实测单镜 11 秒：正式 48.5 s vs 草稿 1.9 s。
        # 代价是推拉会有取整顿挫，但草稿就是看排期与叠层，不看推拉手感。
        return (f"[{i}:v]scale=1080:1920:flags=bicubic,"
                f"zoompan=z='{start:.4f}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
                f":d=1:s=1080x1920:fps={fps},format=yuv420p,settb=1/{fps}[v{i}]")
    return (f"[{i}:v]scale=3240:5760:flags=lanczos,"
            f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":d=1:s=2160x3840:fps={fps},"
            f"scale=1080:1920:flags=lanczos,format=yuv420p,settb=1/{fps}[v{i}]")


def audio_only(story, tl, a):
    """只出混音 m4a（HyperFrames 路线：画面交浏览器渲染，音频仍走这里）。

    与 render() 的两条音频路完全同链：
      · --narr-file：整段音轨直接 apad 到全时长；
      · 逐镜 narr/<id>.mp3：bounds[i]+0.30 起播 → amix → afade → alimiter。
    唯一差别：时长补到 tl['total'] + --tail（与视频端的 tpad/trim 后的总长一致）。
    """
    tail = getattr(a, "tail", 0.0) or 0.0
    total = tl["total"] + tail
    its = items(story)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    ln = getattr(a, "loudnorm", None)
    af = f",loudnorm=I={ln}:TP=-2:LRA=11" if ln is not None else ""
    if a.narr_file:
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", a.narr_file,
               "-af", f"apad=whole_dur={total:.3f}{af}",
               "-c:a", "aac", "-b:a", "192k", "-ar", "44100", a.out]
    else:
        narr = [os.path.join(a.narr, f"{it['id']}.mp3") for it in its]
        have = [i for i, x in enumerate(narr) if os.path.exists(x)]
        if not have:
            sys.exit("没有任何旁白音频（narr/ 里找不到 <镜号>.mp3，也没给 --narr-file）")
        args, fc = [], []
        for idx, i in enumerate(have):
            args += ["-i", narr[i]]
            ms = int((tl["bounds"][i] + 0.30) * 1000)
            fc.append(f"[{idx}:a]aformat=channel_layouts=stereo,adelay={ms}|{ms}[a{i}]")
        fc.append(("".join(f"[a{i}]" for i in have) + "amix=inputs=%d:normalize=0:duration=longest,apad,atrim=0:%.3f,"
                  "afade=t=in:st=0:d=0.4,afade=t=out:st=%.3f:d=0.9,"
                  "alimiter=limit=0.50:level=disabled"
                  + (f",loudnorm=I={ln}:TP=-2:LRA=11" if ln is not None else "")
                  + "[amix]") % (len(have), total, max(0.0, total - 1.0)))
        cmd = ["ffmpeg", "-y", "-loglevel", "error"] + args + [
            "-filter_complex", ";".join(fc), "-map", "[amix]",
            "-c:a", "aac", "-b:a", "192k", "-ar", "44100", a.out]
    print(f"混音 {a.out}（总长 {total} s · "
          f"{'整段音轨 ' + a.narr_file if a.narr_file else '逐镜旁白'}）")
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit("ffmpeg 混音失败：\n" + r.stderr[-1500:])
    return a.out


def render(story, tl, a):
    """storyboard + 素材 → 成片。图取 info/（带信息层），没有就退回 sheets/。"""
    fps = int(story.get("video", {}).get("fps", 24))
    trans = tl.get("trans") or 0.4
    its = items(story)
    args, ins = [], []
    for i, it in enumerate(its):
        p = it.get("image", "")
        cand = [os.path.join(a.info, os.path.basename(p)),
                os.path.join(a.panels, os.path.basename(p)), p]
        src = next((c for c in cand if c and os.path.exists(c)), None)
        if not src:
            sys.exit(f"缺图：{it['id']}（试过 {cand}）")
        ins.append(src)
        args += ["-loop", "1", "-framerate", str(fps), "-t", f"{tl['segs'][i]:.3f}", "-i", src]
    nf = len(ins)
    # 注意：不要再为叠层重复挂一遍 -loop 输入。ffmpeg 会真的去解码那批
    # 全时长图像流（13 路 × 122 秒 = 十分钟），而叠层用的是单帧 PNG。

    fc = [seg_filter(i, tl["segs"][i], its[i].get("zoom", "in"), fps, trans, a.draft)
          for i in range(nf)]
    prev, cum = "v0", tl["segs"][0]
    for i in range(1, nf):
        out = f"x{i}" if i < nf - 1 else "base"
        fc.append(f"[{prev}][v{i}]xfade=transition=fade:duration={trans}:offset={tl['offsets'][i-1]:.3f}[{out}]")
        prev = out
    # 信息层：单帧输入 + overlay，按镜的可见窗口 enable。
    # 绝不能烤进原图——zoompan 会连字一起缩放：out 镜 z=1.10 时
    # 卡片下缘从 0.800 被推到 0.773，看着就是“偏上”。
    # 换字时机（2026-12-25 李贺期用户规则）：溶解/推拉进行期间字幕**不许变化**，
    # 换点放在溶解**结束**（bounds+trans/2），不是中点。旧中点换法在
    # 画面还叠着上一镜时就翻字，看着像字幕抢拍。
    lay_inputs, lay_filters, prev2 = [], [], prev
    if a.layers:
        k = nf
        for i, it in enumerate(its):
            f = os.path.join(a.layers, f"{it['id']}.png")
            if not os.path.exists(f):
                continue
            args += ["-i", f]
            b0 = tl["bounds"][i] + (trans / 2 if i else 0.0)
            b1 = (min(tl["bounds"][i + 1] + trans / 2, tl["total"])
                  if i + 1 < len(tl["bounds"]) else tl["total"])
            outn = f"L{i}"
            lay_filters.append(
                f"[{prev2}][{k}:v]overlay=0:0:enable='between(t,{b0:.3f},{b1:.3f})'[{outn}]")
            prev2, k = outn, k + 1
        fc += lay_filters
        prev = prev2

    tail = getattr(a, "tail", 0.0) or 0.0
    fc.append(f"[{prev2}]tpad=stop_mode=clone:stop_duration={0.4 + tail:.3f},"
              f"trim=0:{tl['total'] + tail:.3f},setpts=N/{fps}/TB,"
              f"fade=t=out:st={tl['total'] + tail - 0.9:.3f}:d=0.9[out]")

    if a.narr_file:                   # 整段一条音轨：直接映射，不用 adelay/amix
        # ⚠ 音轨索引 = 图像输入数 + 叠层输入数。--layers 会在图像之后继续追加 -i，
        #   只按 nf 算会指到一个不存在的流（实测 24 图 + 20 层 → 音轨在 44，不是 24）。
        aidx = nf + len(lay_filters)
        args += ["-i", a.narr_file]
        cmd0 = ["ffmpeg", "-y", "-loglevel", "error"] + args + [
            "-filter_complex", ";".join(fc), "-map", "[out]",
            "-map", f"{aidx}:a", "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
            # ⚠ pad 要按「视频总长 − 音轨长」算，不能只补 tail 那点。
            #   否则尾屏（纪年卡、作品卡这类无念白的 hold 屏）会被 -shortest 整段切掉。
            "-af", f"apad=whole_dur={tl['total'] + tail:.3f}",
            "-c:v", "libx264", "-crf", "20" if a.draft else "18",
            "-preset", "veryfast" if a.draft else "medium",
            "-pix_fmt", "yuv420p", "-r", str(fps), "-shortest",
            "-movflags", "+faststart", a.out]
        print(f"渲染 {a.out}（{nf} 屏 · {tl['total']} s · 整段音轨 {a.narr_file}）")
        r = subprocess.run(cmd0, capture_output=True, text=True)
        if r.returncode:
            sys.exit("ffmpeg 失败：\n" + r.stderr[-1500:])
        return a.out

    narr = [os.path.join(a.narr, f"{it['id']}.mp3") for it in its]
    have = [i for i, x in enumerate(narr) if os.path.exists(x)]
    if have:
        for i in have:                      # 音频单独作为输入接在图之后
            args += ["-i", narr[i]]
        for i in have:
            ms = int((tl["bounds"][i] + 0.30) * 1000)
            fc.append(f"[{nf + have.index(i)}:a]aformat=channel_layouts=stereo,"
                      f"adelay={ms}|{ms}[a{i}]")
        fc.append("".join(f"[a{i}]" for i in have) +
                  "amix=inputs=%d:normalize=0:duration=longest,apad,atrim=0:%.3f,"
                  "afade=t=in:st=0:d=0.4,afade=t=out:st=%.3f:d=0.9,"
                  "alimiter=limit=0.50:level=disabled[amix]"
                  % (len(have), tl["total"], max(0.0, tl["total"] - 1.0)))
    cmd = ["ffmpeg", "-y", "-loglevel", "error"] + args + [
        "-filter_complex", ";".join(fc), "-map", "[out]"]
    cmd += ["-map", "[amix]", "-c:a", "aac", "-b:a", "192k", "-ar", "44100"] if have else ["-an"]
    preset = "veryfast" if a.draft else "medium"
    cmd += ["-c:v", "libx264", "-crf", "20" if a.draft else "18", "-preset", preset, "-pix_fmt", "yuv420p",
            "-r", str(fps), "-movflags", "+faststart", a.out]
    print(f"渲染 {a.out}（{nf} 屏 · {tl['total']} s · "
          f"{'有配音 ' + str(len(have)) + ' 句' if have else '无声草稿'}）")
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit("ffmpeg 失败：\n" + r.stderr[-1500:])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("storyboard")
    ap.add_argument("--panels", default="panels")
    ap.add_argument("--narr", default="narr")
    ap.add_argument("--out", default="out.mp4")
    ap.add_argument("--trans", type=float, default=None, help="溶解秒数，默认取 storyboard 里的值")
    ap.add_argument("--plan-only", action="store_true", help="只打印时间轴，不渲染")
    ap.add_argument("--narr-file", help="整段音轨（配合 --timings 用，代替 narr/<镜号>.mp3）")
    ap.add_argument("--timings", help="align_shots.py 产出的 narr_shots.json")
    ap.add_argument("--cover", help="内嵌封面 PNG（attached_pic）")
    ap.add_argument("--tail", type=float, default=1.2,
                    help="结尾留白秒数：淡出黑场＋音频补尾，避免 -shortest 切掉最后一句")
    ap.add_argument("--layers", help="透明信息层目录（stamp_info 产出）。"
                    "给了就叠在推拉之上，卡片不再被 zoompan 带偏")
    ap.add_argument("--draft", action="store_true",
                    help="草稿：跳过 3× 上采样与逐帧推拉，veryfast 编码，快一个数量级")
    ap.add_argument("--info", default=None, help="带信息层的图目录（优先于 --panels）。"
                    "⚠ 与 --layers 同用会双重叠字：给了 --layers 又没显式给 --info 时，"
                    "自动改用 --panels 原图（2026-12-20《王维》实测：默认 info/ 烘字图＋透明层=字幕出现两遍）")
    ap.add_argument("--audio-only", action="store_true",
                    help="只出混音 m4a（HyperFrames 路线：plan_to_hyperframes.py 调它）")
    ap.add_argument("--loudnorm", type=float, default=None,
                    help="audio-only 时给混音做 loudnorm（如 -15 对齐发布版；不给则保持 build_video 原始电平）")
    a = ap.parse_args()
    if a.info is None:
        # 防呆：--layers 走透明叠层时，底图必须用无字原图，否则信息出现两遍
        a.info = "info" if (not a.layers and os.path.isdir("info")) else a.panels

    with open(a.storyboard, encoding="utf-8") as f:
        story = yaml.safe_load(f)
    story["_narr_dir"] = a.narr
    timings = json.load(open(a.timings, encoding="utf-8")) if a.timings else None
    trans = a.trans if a.trans is not None else float(story.get("video", {}).get("transition", 0.4))

    t = plan(story, trans, timings)
    its = items(story)
    print(f"屏数 {len(t['segs'])}（含标题屏与收束屏）｜溶解 {trans} s｜总长 {t['total']} s")
    print(f"{'镜':<10}{'可见':>8}{'段长':>8}{'offset':>9}{'可见起':>9}{'来源':>8}")
    for i, v in enumerate(t["visible"]):
        off = t["offsets"][i - 1] if i else 0.0
        src = "实测" if os.path.exists(os.path.join(a.narr, f"{its[i]['id']}.mp3")) \
              else ("hold" if its[i].get("hold") else
                    ("按稿" if (its[i].get("narration") or "").strip() else "占位"))
        print(f"{its[i]['id']:<12}{v:>8.2f}{t['segs'][i]:>8.2f}"
              f"{off:>9.2f}{t['bounds'][i]:>9.2f}{src:>8}")
    missing = [x["id"] for x in its
               if not os.path.exists(os.path.join(a.narr, f"{x['id']}.mp3"))]
    if missing:
        print(f"\n无音频的屏：{len(missing)}/{len(its)}")
    noimg = [x["image"] for x in its if x.get("image") and not os.path.exists(x["image"])]
    if noimg:
        print(f"缺图 {len(noimg)} 张：{', '.join(noimg[:6])}{' …' if len(noimg) > 6 else ''}")

    if a.plan_only:
        print(json.dumps(t, ensure_ascii=False))
        return
    if a.audio_only:
        audio_only(story, t, a)
        return
    render(story, t, a)


if __name__ == "__main__":
    main()