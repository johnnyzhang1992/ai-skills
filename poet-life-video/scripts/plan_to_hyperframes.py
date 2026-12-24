#!/usr/bin/env python3
"""合成路线 B：storyboard.yaml → HyperFrames 工程并渲染（与 build_video.py 同一排期）。

用法（参数与 build_video.py 同构）：
    python3 -m scripts.plan_to_hyperframes storyboard.yaml \
        --timings narr_shots.json --narr-file narr/念白V1.mp3 \
        --layers info-layers --info sheets --check           # 只生成 + lint
    python3 -m scripts.plan_to_hyperframes storyboard.yaml ... --render   # 出 build/hf/成片-hf.mp4

与 build_video.py 的关系（与 gushi-poem-video 路线 B 同一套设计）：
  · 时间轴数学完全复用 build_video.plan()（segse/offsets/bounds/total，溶解中点落字）；
  · 音频不走浏览器：调 `build_video.py --audio-only` 出 assets/audio/mix.m4a
    （整段音轨或逐镜 amix+afade+alimiter，与 ffmpeg 路同一链）；
  · 画面交 HyperFrames（headless Chrome + FFmpeg）：
      - 溶解 = GSAP opacity（入段 0→1，时长 --trans，起点 = offsets[i-1]）
      - 推拉 = GSAP scale：in 1.00→1.06 / out 1.10→1.00 / none 静止（带 data-hold）
      - 透明信息层 = info-layers/<id>.png，按 bounds[i]..bounds[i+1] 硬切显示
      - 尾 --tail 秒：tpad 等价 = 末镜延长 + 黑幕 overlay 0→1 淡出 0.9s（与 ffmpeg fade=t=out 同位置）
  · --render 调 hyperframes render（默认 crf19；别用默认 crf16，体积会翻三倍）。
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import build_video as bv  # noqa: E402 复用 time 轴数学与 items()/yaml 装载

W, H = 1080, 1920
VIDEO_EXT = (".mp4", ".mov", ".webm", ".m4v")


def place(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(dst):
        os.remove(dst)
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def find_gsap():
    cand = os.path.join(SKILL_DIR, "templates", "gsap.min.js")
    if os.path.exists(cand):
        return cand
    raise SystemExit("  ✗ 缺 templates/gsap.min.js（离线渲染必需，别用 CDN）")


def find_browser():
    if os.environ.get("HYPERFRAMES_BROWSER_PATH"):
        return os.environ["HYPERFRAMES_BROWSER_PATH"]
    root = os.path.expanduser("~/.cache/hyperframes/chrome/chrome-headless-shell")
    if os.path.isdir(root):
        for v in sorted(os.listdir(root), reverse=True):
            for exe in ("chrome-headless-shell-mac-arm64/chrome-headless-shell",
                        "chrome-headless-shell-mac-x64/chrome-headless-shell",
                        "chrome-headless-shell-linux64/chrome-headless-shell"):
                p = os.path.join(root, v, exe)
                if os.path.exists(p):
                    return p
    return None


def zoom_tween(sel, mode, start, span):
    if mode == "out":
        return (f'      tl.fromTo("{sel}", {{scale:1.10}}, '
                f'{{scale:1.00, duration:{span:.3f}, ease:"none"}}, {start:.3f});')
    if mode == "none":
        return f'      tl.set("{sel}", {{scale:1.0}}, {start:.3f});'
    # 默认 in：与 build_video.seg_filter 一致 1.00→1.06
    return (f'      tl.fromTo("{sel}", {{scale:1.00}}, '
            f'{{scale:1.06, duration:{span:.3f}, ease:"none"}}, {start:.3f});')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("storyboard")
    ap.add_argument("--panels", default="panels")
    ap.add_argument("--narr", default="narr")
    ap.add_argument("--layers", default=None, help="透明信息层目录（info-layers）")
    ap.add_argument("--info", default=None, help="底图目录（优先于 --panels）；与 --layers 同用会双重叠字")
    ap.add_argument("--trans", type=float, default=None)
    ap.add_argument("--tail", type=float, default=1.2)
    ap.add_argument("--narr-file", default=None)
    ap.add_argument("--timings", default=None)
    ap.add_argument("--fps", type=int, default=None)
    ap.add_argument("--layer-fade", type=float, default=0.0,
                    help="信息层淡入淡出秒数；默认 0 = 硬切（与 ffmpeg overlay enable 一致）")
    ap.add_argument("--out-dir", default="build/hf")
    ap.add_argument("--out", default=None, help="渲染输出，默认 <out-dir>/成片-hf.mp4")
    ap.add_argument("--crf", type=int, default=19)
    ap.add_argument("--loudnorm", type=float, default=None,
                    help="混音 loudnorm 目标（如 -15 对齐发布版；不给=build_video 原始电平）")
    ap.add_argument("--remix", action="store_true", help="强制重跑 --audio-only 混音")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()

    if a.info is None:
        a.info = "info" if (not a.layers and os.path.isdir("info")) else a.panels

    with open(a.storyboard, encoding="utf-8") as f:
        story = bv.yaml.safe_load(f)
    story["_narr_dir"] = a.narr
    timings = json.load(open(a.timings, encoding="utf-8")) if a.timings else None
    trans = a.trans if a.trans is not None else float(story.get("video", {}).get("transition", 0.4))
    fps = a.fps or int(story.get("video", {}).get("fps", 24))

    tl = bv.plan(story, trans, timings)
    its = bv.items(story)
    total = round(tl["total"] + a.tail, 3)
    print(f"屏数 {len(tl['segs'])}｜溶解 {trans} s｜时间轴 {tl['total']} s｜含尾 {total} s｜{fps} fps")

    out_dir = a.out_dir
    adir = os.path.join(out_dir, "assets")
    for sub in ("scenes", "layers", "audio", "js"):
        os.makedirs(os.path.join(adir, sub), exist_ok=True)

    # ── 1 音频：build_video.py --audio-only（同一链） ──
    mix = os.path.join(adir, "audio", "mix.m4a")
    if a.remix or not os.path.exists(mix):
        cmd = [sys.executable, os.path.join(HERE, "build_video.py"), a.storyboard,
               "--panels", a.panels, "--narr", a.narr,
               "--trans", str(trans), "--tail", str(a.tail),
               "--audio-only", "--out", mix]
        if a.loudnorm is not None:
            cmd += ["--loudnorm", str(a.loudnorm)]
        if a.narr_file:
            cmd += ["--narr-file", a.narr_file]
        if a.timings:
            cmd += ["--timings", a.timings]
        print("  · 混音：build_video.py --audio-only")
        r = subprocess.run(cmd, capture_output=True, text=True)
        for line in (r.stdout or "").strip().splitlines()[-2:]:
            print("   ", line)
        if r.returncode != 0:
            print(r.stderr[-800:])
            raise SystemExit("  ✗ 混音失败")

    # ── 2 画面 + 信息层 + GSAP 时间轴 ──
    scenes, layers, tweens = [], [], []
    for i, it in enumerate(its):
        p = it.get("image", "")
        cand = [os.path.join(a.info or "", os.path.basename(p)),
                os.path.join(a.panels, os.path.basename(p)), p]
        src = next((c for c in cand if c and os.path.exists(c)), None)
        if not src:
            raise SystemExit(f"  ✗ 缺图：{it['id']}（试过 {cand}）")
        ext = os.path.splitext(src)[1].lower() or ".png"
        dst = os.path.join("assets", "scenes", f"s{i:02d}{ext}")
        place(src, os.path.join(out_dir, dst))
        s = 0.0 if i == 0 else tl["offsets"][i - 1]
        d = tl["segs"][i] + (a.tail if i == len(its) - 1 else 0.0)  # 末镜延长 --tail（= ffmpeg tpad clone）
        mode = it.get("zoom", "in")
        hold = " data-hold" if mode == "none" else ""
        fade_css = "" if i == 0 else "opacity:0;"
        if ext in VIDEO_EXT or src.lower().endswith(VIDEO_EXT):
            scenes.append(
                f'      <video id="s{i}" class="scene clip"{hold} src="{dst}" muted playsinline preload="auto"\n'
                f'        data-start="{s:.3f}" data-duration="{d:.3f}" data-track-index="{i}"\n'
                f'        style="{fade_css}z-index:{i + 1}"></video>')
        else:
            scenes.append(
                f'      <img id="s{i}" class="scene clip"{hold} src="{dst}" alt=""\n'
                f'        data-start="{s:.3f}" data-duration="{d:.3f}" data-track-index="{i}"\n'
                f'        style="{fade_css}z-index:{i + 1}" />')
        tweens.append(zoom_tween(f"#s{i}", mode, s, d))
        if i > 0:
            tweens.append(
                f'      tl.fromTo("#s{i}", {{opacity:0}}, {{opacity:1, duration:{trans:.3f}, ease:"none"}}, {s:.3f});')

    if a.layers:
        for i, it in enumerate(its):
            f = os.path.join(a.layers, f"{it['id']}.png")
            if not os.path.exists(f):
                continue
            dst = os.path.join("assets", "layers", f"L{i:02d}.png")
            place(f, os.path.join(out_dir, dst))
            b0 = tl["bounds"][i]
            b1 = tl["bounds"][i + 1] if i + 1 < len(tl["bounds"]) else tl["total"]
            dur = round(b1 - b0, 3)
            layers.append(
                f'      <img id="L{i}" class="layer clip" src="{dst}" alt=""\n'
                f'        data-start="{b0:.3f}" data-duration="{dur:.3f}" data-track-index="{50 + i}"\n'
                f'        style="z-index:{50 + i}" />')
            if a.layer_fade > 0:
                fd = min(a.layer_fade, dur / 3)
                tweens.append(f'      tl.fromTo("#L{i}", {{opacity:0}}, {{opacity:1, duration:{fd:.3f}, ease:"power1.out"}}, {b0:.3f});')
                tweens.append(f'      tl.to("#L{i}", {{opacity:0, duration:{fd:.3f}, ease:"power1.in"}}, {b1 - fd:.3f});')

    # 尾：黑幕淡出（等价 ffmpeg 的 fade=t=out:st=total-0.9:d=0.9 在最后）
    tweens.append(
        f'      tl.fromTo("#fadeout", {{opacity:0}}, {{opacity:1, duration:0.9, ease:"none"}}, {max(0.0, total - 0.9):.3f});')

    place(find_gsap(), os.path.join(adir, "js", "gsap.min.js"))

    html = f'''<!doctype html>
<html lang="zh">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={W}, height={H}" />
    <script src="assets/js/gsap.min.js"></script>
    <style>
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ width: {W}px; height: {H}px; overflow: hidden; background: #000; }}
      #root {{ position: relative; width: {W}px; height: {H}px; overflow: hidden; background: #000; }}
      .scene {{
        position: absolute; left: 0; top: 0; width: {W}px; height: {H}px;
        object-fit: cover; transform-origin: 50% 50%;
        will-change: transform, opacity; backface-visibility: hidden;
      }}
      .layer {{
        position: absolute; left: 0; top: 0; width: {W}px; height: {H}px;
        pointer-events: none; will-change: opacity;
      }}
      #fadeout {{
        position: absolute; left: 0; top: 0; width: {W}px; height: {H}px;
        background: #000; opacity: 0; z-index: 900; pointer-events: none;
      }}
    </style>
  </head>
  <body>
    <div
      id="root"
      data-composition-id="main"
      data-start="0"
      data-duration="{total}"
      data-width="{W}"
      data-height="{H}"
      data-fps="{fps}"
    >
{chr(10).join(scenes)}
{chr(10).join(layers)}
      <div id="fadeout"></div>
      <audio id="mix" class="clip" src="assets/audio/mix.m4a" data-start="0"
        data-duration="{total:.3f}" data-track-index="100" preload="auto"></audio>
    </div>
    <script>
      window.__timelines = window.__timelines || {{}};
      const tl = gsap.timeline({{ paused: true }});
{chr(10).join(tweens)}
      tl.set({{}}, {{}}, {total:.3f});
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
'''
    open(os.path.join(out_dir, "index.html"), "w").write(html)
    json.dump({
        "engine": "hyperframes", "fps": fps, "trans": trans, "tail": a.tail,
        "total": total, "timeline_total": tl["total"], "segs": tl["segs"],
        "offsets": tl["offsets"], "bounds": tl["bounds"], "visible": tl.get("visible"),
        "layers_dir": a.layers, "info_dir": a.info,
        "shots": [it["id"] for it in its],
    }, open(os.path.join(out_dir, "plan.json"), "w"), ensure_ascii=False, indent=1)
    json.dump({"$schema": "https://hyperframes.heygen.com/schema/hyperframes.json",
               "registry": "https://raw.githubusercontent.com/heygen-com/hyperframes/main/registry",
               "paths": {"blocks": "compositions", "components": "compositions/components",
                         "assets": "assets"},
               "media": {"autoProxy": True}},
              open(os.path.join(out_dir, "hyperframes.json"), "w"), ensure_ascii=False, indent=2)
    print(f"  ✓ 工程 {os.path.abspath(out_dir)}/index.html（{len(scenes)} 屏 / {len(layers)} 信息层 / 1 音频）")

    env = os.environ.copy()
    bpath = find_browser()
    if bpath:
        env["HYPERFRAMES_BROWSER_PATH"] = bpath
    if a.check:
        r = subprocess.run(["npx", "-y", "hyperframes", "check"], cwd=out_dir, env=env)
        if r.returncode != 0:
            print("  ⚠ hyperframes check 未通过（见上）")
    if a.render:
        if not bpath:
            raise SystemExit("  ✗ 找不到 chrome-headless-shell：设 HYPERFRAMES_BROWSER_PATH，"
                             "或 `npx -y hyperframes browser ensure`（国内走 npmmirror，见 references/assembly.md）")
        out = a.out or os.path.join(out_dir, "成片-hf.mp4")
        cmd = ["npx", "-y", "hyperframes", "render", "--fps", str(fps),
               "--crf", str(a.crf), "--output", os.path.abspath(out)]
        print("  · hyperframes render", " ".join(cmd))
        r = subprocess.run(cmd, cwd=out_dir, env=env)
        if r.returncode != 0:
            raise SystemExit("  ✗ 渲染失败")
        print(f"  ✓ {out}  {os.path.getsize(out) / 1048576:.1f} MB")
    else:
        print(f"  下一步： cd {out_dir} && HYPERFRAMES_BROWSER_PATH={bpath or '<shell>'} npx -y hyperframes preview")


if __name__ == "__main__":
    main()
