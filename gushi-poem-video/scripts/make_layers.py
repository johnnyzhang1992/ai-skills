#!/usr/bin/env python3
"""生成竖排题字的【透明叠层】，不是带字的整图。

为什么不用「题字图 − 原图」求差：
  ① 喂 .jpg 会把 JPEG 重压缩噪声抠进来（实测占全图 4.53%，成片满屏白点）；
  ② 白字压亮雪时差值≈0，阈值一卡把字本身丢掉，只剩淡影。
  差值法只对「深底亮字」成立。

用法：
  from make_layers import text_layer
  L = text_layer([('长相思·山一程',190,108,116,200), ('清·纳兰性德',398,62,68,256)],
                 plate=0, shadow_alpha=175, shadow_blur=7)
  L.save('layers/t0.png')          # 1080×1920 RGBA

lines 每项 = (文字, 距右边缘[, 字身[, 字距[, 顶端]]])，右列在前。
"""
import glob, os
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920


def find_font():
    """Kaiti SC Bold = index 3。剪映没有这支字体，所以字幕必须走透明 PNG。"""
    for c in (glob.glob('/System/Library/AssetsV2/com_apple_MobileAsset_Font*/*/AssetData/Kaiti.ttc')
              + ['/System/Library/Fonts/Kaiti.ttc']):
        if os.path.exists(c):
            try:
                ImageFont.truetype(c, 60, index=3); return c
            except Exception:
                continue
    raise SystemExit('找不到 Kaiti.ttc')


FONT = find_font()


def text_layer(lines, size=80, step=88, plate=0, shadow_alpha=175, shadow_blur=7,
               stroke=0, stroke_alpha=255, stroke_blur=1.2,
               color=(252, 251, 247, 255), shadow_color=(0, 0, 0), plate_color=(20, 24, 28),
               plate_pad=26, plate_blur=24, top=250, wh=(W, H)):
    """返回 RGBA：只有底衬/描影/笔画不透明，可直接 overlay 到任何画面。"""
    w, h = wh
    out = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    cols = []
    for spec in lines:
        text, right = spec[0], spec[1]
        sz = spec[2] if len(spec) > 2 else size
        st = spec[3] if len(spec) > 3 else round(sz * 1.1)
        tp = spec[4] if len(spec) > 4 else top
        f = ImageFont.truetype(FONT, sz, index=3)
        wmax = max(f.getbbox(c)[2] - f.getbbox(c)[0] for c in text)
        cols.append((text, right, wmax, w - right - wmax, sz, st, tp, f))

    # ① 底衬：每列一块。取总包围盒会在分散布局时盖住全图
    if plate > 0:
        under = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        dr = ImageDraw.Draw(under)
        for text, right, wmax, colx, sz, st, tp, fnt in cols:
            y1 = tp + st * (len(text) - 1) + sz
            dr.rounded_rectangle([colx - plate_pad, tp - plate_pad,
                                  colx + wmax + plate_pad, y1 + plate_pad],
                                 radius=28, fill=tuple(plate_color) + (int(plate),))
        out = Image.alpha_composite(out, under.filter(ImageFilter.GaussianBlur(plate_blur)))

    # ②′ 描边：沿 N 个方向偏移画字，形成贴合笔画的等宽外轮廓。
    #     亮底白字要的是这个，不是 plate——plate 是矩形，放大就是一块灰板
    #     （《山中雪后》实测 plate 150 把日头都压暗了，用户退回）。
    if stroke > 0:
        import math
        ring = Image.new('RGBA', (w, h), (0, 0, 0, 0)); dr = ImageDraw.Draw(ring)
        offs = [(0, 0)]
        for k in range(16):
            ang = k * math.pi / 8
            offs.append((round(math.cos(ang) * stroke, 1), round(math.sin(ang) * stroke, 1)))
        for text, right, wmax, colx, sz, st, tp, fnt in cols:
            y = tp
            for ch in text:
                bb = fnt.getbbox(ch)
                x = colx + (wmax - (bb[2] - bb[0])) / 2 - bb[0]
                for dx, dy in offs:
                    dr.text((x + dx, y + dy), ch, font=fnt,
                            fill=tuple(shadow_color) + (stroke_alpha,))
                y += st      # ⚠ 漏这行会把整列字叠在同一个 y 上，糊成一坨黑
        out = Image.alpha_composite(out, ring.filter(ImageFilter.GaussianBlur(stroke_blur)))

    # ② 描影 ③ 字
    shadow = Image.new('RGBA', (w, h), (0, 0, 0, 0)); ds = ImageDraw.Draw(shadow)
    layer = Image.new('RGBA', (w, h), (0, 0, 0, 0)); dl = ImageDraw.Draw(layer)
    for text, right, wmax, colx, sz, st, tp, fnt in cols:
        y = tp
        for c in text:
            bb = fnt.getbbox(c)
            x = colx + (wmax - (bb[2] - bb[0])) / 2 - bb[0]
            ds.text((x, y), c, font=fnt, fill=tuple(shadow_color) + (shadow_alpha,))
            dl.text((x, y), c, font=fnt, fill=color)
            y += st
    out = Image.alpha_composite(out, shadow.filter(ImageFilter.GaussianBlur(shadow_blur)))
    return Image.alpha_composite(out, layer)


def last_bottom(n, size=80, step=88, top=250):
    """末字底 = 顶 + 字距×(N-1) + 字身，必须 ≤1150"""
    return top + step * (n - 1) + size


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(description='画一层竖排字幕到透明 PNG')
    ap.add_argument('--lines', nargs='+', required=True,
                    help='文字[:右[:字身[:字距[:顶]]]]，右列在前。例：山一程:140:70:76:250')
    ap.add_argument('--plate', type=int, default=0)
    ap.add_argument('--stroke', type=float, default=0,
                    help='贴合笔画的等宽描边像素数。亮底白字用这个（3–4），别用 --plate：'
                         'plate 是矩形，放大就是一块灰板')
    ap.add_argument('--ink', action='store_true',
                    help='墨字白晕——雪景/白墙/晴云等亮底必用（白字对比度会掉到 1.1–1.5:1，等于隐形）')
    ap.add_argument('--shadow-alpha', type=int, default=175,
                    help='描影不透明度，亮底白字提到 255')
    ap.add_argument('--shadow-blur', type=int, default=7,
                    help='描影模糊半径，亮底要的是调小这个值（3），不是调大 alpha')
    ap.add_argument('--out', default='layer.png')
    a = ap.parse_args()
    cols = []
    for s in a.lines:
        p = s.split(':')
        cols.append(tuple([p[0]] + [int(x) for x in p[1:]]))
    kw = dict(color=(26, 26, 30, 255), shadow_color=(252, 251, 247), shadow_alpha=150) if a.ink else {}
    if not a.ink:
        kw = dict(shadow_alpha=a.shadow_alpha, shadow_blur=a.shadow_blur)
    else:
        kw = dict(shadow_alpha=a.shadow_alpha if a.shadow_alpha != 175 else 150,
                  shadow_blur=a.shadow_blur,
                  color=(26, 26, 30, 255), shadow_color=(252, 251, 247))
    L = text_layer(cols, plate=a.plate, stroke=a.stroke, **kw)
    L.save(a.out)
    b = L.split()[3].getbbox()
    print(f"  {a.out}  bbox {b}  不透明 {sum(1 for v in L.split()[3].getdata() if v):,}")
