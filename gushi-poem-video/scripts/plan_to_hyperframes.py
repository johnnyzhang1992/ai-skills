#!/usr/bin/env python3
"""合成路线 B：把与 assemble.py 完全相同的排期参数，编译成 HyperFrames 工程并渲染。

用法（参数与 assemble.py 同构，可直接喂 assemble_args.txt）：
    python3 plan_to_hyperframes.py $(cat assemble_args.txt) --amb narr/amb-bed.mp3 --render
    python3 plan_to_hyperframes.py $(cat assemble_args.txt) --amb narr/amb-bed.mp3 --check   # 只生成+lint

它做什么：
  1. 时长/offset/段长 数学与 assemble.py 完全一致（xfade 输出总长公式），
     --pic 的 :毫秒、--kb in/out/panL/panR/none、--layer 的 @起:止（秒）全部照搬。
  2. 音频不走浏览器：调 `assemble.py --audio-only` 出 build/hf/assets/audio/mix.m4a
     （同一套 ducking + amb + narr + loudnorm I=-16），HyperFrames 里只有一个 audio clip。
  3. 画面交给 HyperFrames（headless Chrome + FFmpeg）：
     - 叠化 = GSAP opacity（入段 0→1，时长 --trans）
     - 推拉/横移 = GSAP scale/x（Chrome GPU 变换，无 zoompan 取整抖动，不需要 3× 上采样）
     - 字幕层 = 透明 PNG 叠层，窗口内显示（默认硬切，--layer-fade 可给淡入淡出）
     - 静止段（kb=none）带 data-hold，否则 lint 报 dead_stretch
  4. --render 调用 `hyperframes render --crf N`；--check 只跑 `hyperframes check` 质量门。

为什么是两条路而不是替换：
  · 画面：HyperFrames 更平滑、可实时预览（hyperframes preview）、可加任意 GSAP 动效；
  · 音频：ducking/loudnorm 仍是 ffmpeg 的活，assemble.py 继续负责；
  · 无 Node/Chrome 环境或要交付剪映时，退回 assemble.py 单条 ffmpeg 命令（路线 A）。
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from assemble import dur, has_audio, parse  # noqa: E402 复用同一套时长/参数解析

VIDEO_EXT = ('.mp4', '.mov', '.webm', '.m4v')
W, H = 1080, 1920


def kb_amp(length, ov):
    """与 assemble.py 同一条幅度公式：3.4s→0.045，7.7s→0.08，钳在 0.03–0.09。"""
    if ov:
        return float(ov)
    return round(min(0.09, max(0.03, 0.045 * length / 3.4)), 4)


def kb_tween(sel, mode, amp, start, span):
    if mode == 'in':
        return (f'      tl.fromTo("{sel}", {{scale:1.0}}, '
                f'{{scale:{1 + amp:.4f}, duration:{span:.3f}, ease:"none"}}, {start:.3f});')
    if mode == 'out':
        return (f'      tl.fromTo("{sel}", {{scale:{1 + amp:.4f}}}, '
                f'{{scale:1.0, duration:{span:.3f}, ease:"none"}}, {start:.3f});')
    if mode in ('panL', 'panR'):
        off = round(W * amp / 2, 1)          # scale 放大后左右各溢出的像素
        x0, x1 = (off, -off) if mode == 'panR' else (-off, off)
        return (f'      tl.set("{sel}", {{scale:{1 + amp:.4f}}}, {start:.3f});\n'
                f'      tl.fromTo("{sel}", {{x:{x0}}}, '
                f'{{x:{x1}, duration:{span:.3f}, ease:"none"}}, {start:.3f});')
    return f'      tl.set("{sel}", {{scale:1.0}}, {start:.3f});'


def place(src, dst):
    """优先硬链接（同卷秒完成、不占双份空间），失败退回复制。"""
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(dst):
        os.remove(dst)
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def find_gsap():
    cand = os.path.join(SKILL_DIR, 'templates', 'gsap.min.js')
    if os.path.exists(cand):
        return cand
    raise SystemExit('  ✗ 缺 templates/gsap.min.js（离线渲染必需，别用 CDN）')


def find_browser():
    if os.environ.get('HYPERFRAMES_BROWSER_PATH'):
        return os.environ['HYPERFRAMES_BROWSER_PATH']
    home = os.path.expanduser('~')
    roots = [os.path.join(home, '.cache', 'hyperframes', 'chrome', 'chrome-headless-shell')]
    for root in roots:
        if not os.path.isdir(root):
            continue
        for v in sorted(os.listdir(root), reverse=True):
            for exe in ('chrome-headless-shell-mac-arm64/chrome-headless-shell',
                        'chrome-headless-shell-mac-x64/chrome-headless-shell',
                        'chrome-headless-shell-linux64/chrome-headless-shell'):
                p = os.path.join(root, v, exe)
                if os.path.exists(p):
                    return p
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pic', nargs='+', required=True)
    ap.add_argument('--narr', nargs='+', required=True)
    ap.add_argument('--amb')
    ap.add_argument('--amb-vol', type=float, default=0.62)
    ap.add_argument('--amb-fade', type=float, default=3.0)
    ap.add_argument('--sfx-vol', type=float, default=0.30)
    ap.add_argument('--sfx-hi', type=float, default=0.85)
    ap.add_argument('--trans', type=float, default=0.4)
    ap.add_argument('--fps', type=int, default=24)
    ap.add_argument('--kb', nargs='*', default=[])
    ap.add_argument('--layer', nargs='*', default=[])
    ap.add_argument('--layer-fade', type=float, default=0.0,
                    help='字幕层淡入淡出秒数；默认 0 = 硬切（技能定稿：字幕在溶解中点硬切）')
    ap.add_argument('--out-dir', default='build/hf', help='HyperFrames 工程目录')
    ap.add_argument('--out', default=None, help='渲染输出，默认 <out-dir>/成片-hf.mp4')
    ap.add_argument('--crf', type=int, default=19,
                    help='画面 CRF（原 ffmpeg 版 crf18；HyperFrames 默认 16 会到 200MB）')
    ap.add_argument('--remix', action='store_true', help='强制重跑 --audio-only 混音')
    ap.add_argument('--render', action='store_true', help='生成后调用 hyperframes render')
    ap.add_argument('--check', action='store_true', help='生成后跑 hyperframes check 质量门')
    a = ap.parse_args()

    pics = [parse(p) for p in a.pic]
    nars = [parse(p) for p in a.narr]
    LEN = [p[1] if p[1] else (dur(p[0]) or 4.0) for p in pics]
    T = a.trans
    offs, cum = [], LEN[0]
    for i in range(1, len(LEN)):
        offs.append(round(cum - T, 3))
        cum = offs[-1] + LEN[i]
    TOTAL = round(cum, 2)
    NW = [(s, round(s + (dur(f) or 0), 3)) for f, s in nars]
    print(f'  offset {offs}\n  段长   {[round(x, 2) for x in LEN]}\n  成片   {TOTAL} s')

    out_dir = a.out_dir
    os.makedirs(out_dir, exist_ok=True)
    adir = os.path.join(out_dir, 'assets')
    for sub in ('scenes', 'layers', 'audio', 'js'):
        os.makedirs(os.path.join(adir, sub), exist_ok=True)

    # ── 1 音频：同一套 ducking + loudnorm，由 assemble.py --audio-only 产出 ──
    mix = os.path.join(adir, 'audio', 'mix.m4a')
    if a.remix or not os.path.exists(mix):
        cmd = [sys.executable, os.path.join(HERE, 'assemble.py'),
               '--pic', *a.pic, '--narr', *a.narr,
               '--amb-vol', str(a.amb_vol), '--amb-fade', str(a.amb_fade),
               '--sfx-vol', str(a.sfx_vol), '--sfx-hi', str(a.sfx_hi),
               '--trans', str(T), '--fps', str(a.fps),
               '--audio-only', '--out', mix]
        if a.amb:
            cmd += ['--amb', a.amb]
        print('  · 混音：assemble.py --audio-only')
        r = subprocess.run(cmd, capture_output=True, text=True)
        print('   ', (r.stdout or '').strip().splitlines()[-1] if r.stdout else '')
        if r.returncode != 0:
            print(r.stderr[-800:])
            raise SystemExit('  ✗ 混音失败')

    # ── 2 画面元素与 GSAP 时间轴 ──
    scenes, layers, tweens = [], [], []
    for i, (p, _) in enumerate(pics):
        s = 0.0 if i == 0 else offs[i - 1]
        e = TOTAL if i == len(pics) - 1 else offs[i]
        is_last = i == len(pics) - 1
        d = (e - s) + (0 if is_last else T)
        mode, _, amp_ov = (a.kb[i] if i < len(a.kb) else 'none').partition(':')
        if mode not in ('in', 'out', 'panL', 'panR', 'none'):
            raise SystemExit(f"  ✗ --kb 不认 '{mode}'（可用 in/out/panL/panR/none）")
        amp = kb_amp(e - s, amp_ov)
        ext = os.path.splitext(p)[1].lower() or '.png'
        dst = os.path.join('assets', 'scenes', f's{i:02d}{ext}')
        place(p, os.path.join(out_dir, dst))
        sel = f'#s{i}'
        hold = ' data-hold' if mode == 'none' else ''
        fade_css = '' if i == 0 else 'opacity:0;'
        if ext in VIDEO_EXT:
            scenes.append(
                f'      <video id="s{i}" class="scene clip"{hold} src="{dst}" muted playsinline preload="auto"\n'
                f'        data-start="{s:.3f}" data-duration="{d:.3f}" data-track-index="{i}"\n'
                f'        style="{fade_css}z-index:{i + 1}"></video>')
        else:
            scenes.append(
                f'      <img id="s{i}" class="scene clip"{hold} src="{dst}" alt=""\n'
                f'        data-start="{s:.3f}" data-duration="{d:.3f}" data-track-index="{i}"\n'
                f'        style="{fade_css}z-index:{i + 1}" />')
        tweens.append(kb_tween(sel, mode, amp, s, e - s))
        if i > 0:
            tweens.append(
                f'      tl.fromTo("{sel}", {{opacity:0}}, {{opacity:1, duration:{T:.3f}, ease:"none"}}, {s:.3f});')
    for j, spec in enumerate(a.layer):
        f, span = spec.rsplit('@', 1)
        st, en = (float(x) for x in span.split(':'))
        if st > 600 or en > 600:
            raise SystemExit(f"  ✗ --layer {spec}：时间单位是【秒】不是毫秒！")
        ext = os.path.splitext(f)[1].lower() or '.png'
        dst = os.path.join('assets', 'layers', f'p{j + 1:02d}{ext}')
        place(f, os.path.join(out_dir, dst))
        layers.append(
            f'      <img id="p{j + 1}" class="layer clip" src="{dst}" alt=""\n'
            f'        data-start="{st:.3f}" data-duration="{en - st:.3f}" data-track-index="{50 + j}"\n'
            f'        style="z-index:{50 + j}" />')
        if a.layer_fade > 0:
            fd = min(a.layer_fade, (en - st) / 3)
            tweens.append(f'      tl.fromTo("#p{j + 1}", {{opacity:0}}, {{opacity:1, duration:{fd:.3f}, ease:"power1.out"}}, {st:.3f});')
            tweens.append(f'      tl.to("#p{j + 1}", {{opacity:0, duration:{fd:.3f}, ease:"power1.in"}}, {en - fd:.3f});')

    place(find_gsap(), os.path.join(adir, 'js', 'gsap.min.js'))

    html = f'''<!doctype html>
<html lang="zh">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={W}, height={H}" />
    <script src="assets/js/gsap.min.js"></script>
    <style>
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ width: {W}px; height: {H}px; overflow: hidden; background: #0b0b0d; }}
      #root {{ position: relative; width: {W}px; height: {H}px; overflow: hidden; background: #0b0b0d; }}
      .scene {{
        position: absolute; left: 0; top: 0; width: {W}px; height: {H}px;
        object-fit: cover; transform-origin: 50% 50%;
        will-change: transform, opacity; backface-visibility: hidden;
      }}
      .layer {{
        position: absolute; left: 0; top: 0; width: {W}px; height: {H}px;
        pointer-events: none; will-change: opacity;
      }}
    </style>
  </head>
  <body>
    <div
      id="root"
      data-composition-id="main"
      data-start="0"
      data-duration="{TOTAL}"
      data-width="{W}"
      data-height="{H}"
      data-fps="{a.fps}"
    >
{chr(10).join(scenes)}
{chr(10).join(layers)}
      <audio id="mix" class="clip" src="assets/audio/mix.m4a" data-start="0"
        data-duration="{TOTAL:.3f}" data-track-index="100" preload="auto"></audio>
    </div>
    <script>
      window.__timelines = window.__timelines || {{}};
      const tl = gsap.timeline({{ paused: true }});
{chr(10).join(tweens)}
      tl.set({{}}, {{}}, {TOTAL:.3f});
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
'''
    open(os.path.join(out_dir, 'index.html'), 'w').write(html)
    json.dump({
        'engine': 'hyperframes', 'fps': a.fps, 'trans': T, 'total': TOTAL,
        'offs': offs, 'lengths': [round(x, 3) for x in LEN],
        'narr_windows': NW, 'kb': a.kb, 'layers': a.layer,
        'pics': [p for p, _ in pics],
    }, open(os.path.join(out_dir, 'plan.json'), 'w'), ensure_ascii=False, indent=1)
    json.dump({'$schema': 'https://hyperframes.heygen.com/schema/hyperframes.json',
               'registry': 'https://raw.githubusercontent.com/heygen-com/hyperframes/main/registry',
               'paths': {'blocks': 'compositions', 'components': 'compositions/components',
                         'assets': 'assets'},
               'media': {'autoProxy': True}},
              open(os.path.join(out_dir, 'hyperframes.json'), 'w'), ensure_ascii=False, indent=2)
    print(f'  ✓ 工程 {os.path.abspath(out_dir)}/index.html（{len(scenes)} 段 / {len(layers)} 字幕层 / 1 音频）')

    env = os.environ.copy()
    bpath = find_browser()
    if bpath:
        env['HYPERFRAMES_BROWSER_PATH'] = bpath
    if a.check:
        r = subprocess.run(['npx', '-y', 'hyperframes', 'check'], cwd=out_dir, env=env)
        if r.returncode != 0:
            print('  ⚠ hyperframes check 未通过（见上）')
    if a.render:
        if not bpath:
            raise SystemExit('  ✗ 找不到 chrome-headless-shell：设 HYPERFRAMES_BROWSER_PATH，'
                             '或 `npx -y hyperframes browser ensure`。'
                             '国内源慢：从 https://cdn.npmmirror.com/binaries/chrome-for-testing/'
                             '<版本>/mac-arm64/chrome-headless-shell-mac-arm64.zip 手动下。')
        out = a.out or os.path.join(out_dir, '成片-hf.mp4')
        cmd = ['npx', '-y', 'hyperframes', 'render', '--fps', str(a.fps),
               '--crf', str(a.crf), '--output', os.path.abspath(out)]
        print('  · hyperframes render', ' '.join(cmd))
        r = subprocess.run(cmd, cwd=out_dir, env=env)
        if r.returncode != 0:
            raise SystemExit('  ✗ 渲染失败')
        print(f'  ✓ {out}  {os.path.getsize(out) / 1048576:.1f} MB')

    if not a.render:
        print(f'  下一步：  cd {out_dir} && HYPERFRAMES_BROWSER_PATH={bpath or "<shell>"} npx -y hyperframes preview   # 实时预览')
        print(f'          或重跑本脚本加 --render')
    _ = has_audio  # 保留导入给将来 video 音轨校验


if __name__ == '__main__':
    main()
