#!/usr/bin/env python3
"""量化验收——代替肉眼看图，省 token。

  python3 check.py --anchor 图.jpg          锚点体检（R−B／饱和／明度）
  python3 check.py --dir imgs/              一组图八查
  python3 check.py --video out.mp4 --sub-layers layers/
"""
import argparse, glob, os, subprocess
from PIL import Image, ImageFilter, ImageStat


def stats(p):
    im = Image.open(p).convert('RGB')
    n = im.width * im.height
    h = im.convert('L').histogram()
    r, g, b = im.split()
    rd, bd = sum(r.getdata()), sum(b.getdata())
    return dict(size=im.size, lum=sum(i * h[i] for i in range(256)) / n,
                hi=sum(h[201:]) / n * 100, lo=sum(h[:40]) / n * 100,
                white=sum(h[245:]) / n * 100,
                rb=(rd - bd) / n, sat=ImageStat.Stat(im.convert('HSV')).mean[1])


def anchor(p, cold=True):
    s = stats(p)
    print(f"  {os.path.basename(p)}  {s['size'][0]}×{s['size'][1]}")
    print(f"    亮度 {s['lum']:.1f}   R−B {s['rb']:+.1f}   饱和 {s['sat']:.1f}")
    if cold:
        ok = s['rb'] <= 20
        print(f"    → 目标冷调：R−B 应 ≤ +20  {'✓ 可用' if ok else '✗ 偏暖褐，不能当冷调任务的锚点——先出风格基线帧'}")
    return s


def region_lum(p, box):
    g = Image.open(p).convert('L').crop(box)
    v = list(g.getdata())
    return sum(v) / len(v)


def group(d, cols=None):
    print(f"{'文件':<22}{'尺寸':>11}{'亮度':>7}{'高光':>7}{'暗部':>7}{'纯白':>7}{'R−B':>8}{'饱和':>7}")
    print('-' * 80)
    for f in sorted(glob.glob(os.path.join(d, '*'))):
        if not f.lower().endswith(('.png', '.jpg', '.jpeg')): continue
        s = stats(f)
        flag = ' ⚠过曝' if s['white'] > 15 else (' ⚠偏暗' if s['lum'] < 55 else '')
        print(f"  {os.path.basename(f):<20}{s['size'][0]}×{s['size'][1]:<5}"
              f"{s['lum']:>7.1f}{s['hi']:>6.1f}%{s['lo']:>6.1f}%{s['white']:>6.1f}%"
              f"{s['rb']:>+8.1f}{s['sat']:>7.1f}{flag}")
    print("\n  判据：纯白>230 超 15% = 过曝（先出风格基线帧或后期压高光，别重抽）；"
          "\n        跨分辨率比锐度要用相对坐标裁同一块内容，固定像素框是假的。")


def subtitle(p, box, min_lum=0.4):
    """验字幕：量字列亮像素占比。box=(x0,y0,x1,y1)"""
    im = Image.open(p).convert('L').crop(box)
    v = list(im.getdata())
    bright = sum(1 for x in v if x > 225) / len(v) * 100
    xs = [i % im.width for i, x in enumerate(v) if x > 225]
    ys = [i // im.width for i, x in enumerate(v) if x > 225]
    bb = (box[0] + min(xs), box[1] + min(ys), box[0] + max(xs), box[1] + max(ys)) if xs else None
    return bright, bb


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--anchor'); ap.add_argument('--dir')
    ap.add_argument('--video'); ap.add_argument('--t', type=float, default=0.0)
    ap.add_argument('--box', type=int, nargs=4, default=(860, 250, 940, 860))
    ap.add_argument('--warm', action='store_true')
    a = ap.parse_args()
    if a.anchor:
        anchor(a.anchor, cold=not a.warm)
    if a.dir:
        group(a.dir)
    if a.video:
        tmp = '/tmp/_chk.png'
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-ss', str(a.t), '-i', a.video,
                        '-frames:v', '1', tmp], capture_output=True)
        b, bb = subtitle(tmp, tuple(a.box))
        print(f"  t={a.t}s  字列亮像素 {b:.2f}%  bbox {bb}"
              f"  {'✓ 有字' if b > 0.4 else '✗ 找不到字'}")
        print("  右边缘应 ≈940（正文右140 定稿）；偏差 >6px 说明画中画被缩放过")
