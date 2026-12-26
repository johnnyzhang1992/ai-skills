#!/usr/bin/env python3
"""诗人传播客方版封面（1400×1400）：底部图＋横排诗人姓名大字＋一行诗句。

版式对齐李白/杜甫成品：姓名居中偏上、诗句单行在其下，白字重描影。
方版不能从竖版图直裁（会丢标题/切主体）——用 1:1 底图单独排。

  python3 podcast_cover.py --src 封面底图.png --name 王维 \
      --line "深林人不知，明月来相照" --out 封面-播客-1x1.png
"""
import argparse, glob, os
from PIL import Image, ImageDraw, ImageFont

W = H = 1400


def find_font():
    for c in (glob.glob('/System/Library/AssetsV2/com_apple_MobileAsset_Font*/*/AssetData/Kaiti.ttc')
              + ['/System/Library/Fonts/Kaiti.ttc']):
        if os.path.exists(c):
            try:
                ImageFont.truetype(c, 60, index=3); return c
            except Exception:
                continue
    raise SystemExit('找不到 Kaiti.ttc')


def draw_center(d, ov, cx, y, txt, size, font, fill, shadow, sa, blur_off, off=None, blur=None):
    """先铺单向柔影（独立层+高斯模糊），再画字——顺序写反字会变黑（SKILL.md 警告）。
    旧版是 8 向无模糊硬阴影（±6px），视觉上等于 6px 粗描边；2026-12-22 按文档定稿改单向柔影。"""
    f = ImageFont.truetype(font, size)
    w = d.textlength(txt, font=f)
    x = cx - w / 2
    off = off or (max(2, blur_off), max(2, blur_off))
    blur = blur if blur is not None else max(3, blur_off * 1.4)
    from PIL import Image as _I, ImageFilter
    sh = _I.new('RGBA', ov.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((x + off[0], y + off[1]), txt, font=f, fill=shadow + (sa,))
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    ov.alpha_composite(sh)
    d.text((x, y), txt, font=f, fill=fill)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True)
    ap.add_argument('--name', required=True, help='诗人姓名（横排大字）')
    ap.add_argument('--line', help='诗句（单行横排，含标点 ≤16 字）')
    ap.add_argument('--top', type=int, default=70, help='姓名上边界 y')
    ap.add_argument('--name-size', type=int, default=300)
    ap.add_argument('--line-size', type=int, default=92)
    ap.add_argument('--bright', type=float, default=0.88, help='底图压暗系数（方版别压太狠，图小）')
    ap.add_argument('--out', default='封面-播客-1x1.png')
    a = ap.parse_args()

    im = Image.open(a.src).convert('RGB')
    s = min(im.size)
    im = im.crop(((im.width - s) // 2, (im.height - s) // 2,
                  (im.width - s) // 2 + s, (im.height - s) // 2 + s)).resize((W, H), Image.LANCZOS)
    from PIL import ImageEnhance
    im = ImageEnhance.Brightness(im).enhance(a.bright)
    base = im.convert('RGBA')
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    font = find_font()

    draw_center(d, ov, W / 2, a.top, a.name, a.name_size, font,
                (252, 251, 247, 255), (10, 12, 20), 205, 6, off=(11, 11), blur=8)
    if a.line:
        n = len(a.line)
        ls = min(a.line_size, int((W - 160) / max(n, 1)))   # 单行不越界，超宽自动缩
        draw_center(d, ov, W / 2, a.top + a.name_size + 70, a.line, ls, font,
                    (252, 251, 247, 255), (10, 12, 20), 185, 4, off=(6, 6), blur=5)
    out = Image.alpha_composite(base, ov).convert('RGB')
    out.save(a.out)
    out.save(a.out.rsplit('.', 1)[0] + '.jpg', quality=88)
    sz = os.path.getsize(a.out.rsplit('.', 1)[0] + '.jpg') / 1048576
    print(f'  ✓ {a.out} 1400×1400（jpg {sz:.2f} MB，Apple 上限 2 MB）')


if __name__ == '__main__':
    main()
