#!/usr/bin/env python3
"""封面与尾帧全文卡——PIL 本地合成，0 积分。

  python3 make_cards.py cover  --src imgs/f2.jpg --title 长相思·山一程 --author 清·纳兰性德 --line 夜深千帐灯 --out cover/封面.png
  python3 make_cards.py full   --src imgs/f4.jpg --title 长相思·山一程 --author 纳兰性德〔清代〕 --lines 山一程，水一程，身向榆关那畔行， 夜深千帐灯。 ...

封面：底**不要压太暗**（保住它被选中的理由），右上竖版标题+作者，可选左下一句诗。
尾帧：底压到亮度 ~40，正文横排居中、按原文自然换行，整块迭代居中到 (540,960)。
"""
import argparse, os
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont
from make_layers import text_layer, FONT

W, H = 1080, 1920


def darken(src, bright, sat=0.85, blur=1.2):
    im = Image.open(src).convert('RGB')
    im = ImageEnhance.Brightness(im).enhance(bright)
    im = ImageEnhance.Color(im).enhance(sat)
    return im.filter(ImageFilter.GaussianBlur(blur))


def cover(src, title, author, line=None, out='cover.png', plate=0):
    """右上竖版：标题 108/116 右190 顶200；作者 62/68 右398 低56；诗句 80/88 左下"""
    base = darken(src, 0.66, 0.88, 0.8)          # 只压 1/3，保住灯海/主体
    cols = [(title, 190, 108, 116, 200), (author, 398, 62, 68, 256)]
    if line:
        cols.append((line, 880, 80, 88, 1200))   # 距底 ~257；1368 会把末字压到人物头上且撞平台底部信息栏
    L = text_layer(cols, plate=plate, shadow_alpha=185, shadow_blur=8)
    Image.alpha_composite(base.convert('RGBA'), L).convert('RGB').save(out, quality=95)
    print(f"  ✓ {out}  字层 bbox {L.split()[3].getbbox()}")


def hcenter(src, lines, out='card.png', bright=0.30, sat=0.72, blur=1.4, gap_scale=1.0):
    """横排居中卡片，迭代到中心 = (540, 960)。
    lines = [(文字, 字身, 行后间距), ...]"""
    base = darken(src, bright, sat, blur)
    h = base.convert('L').histogram(); n = sum(h)
    print(f"  底亮度 {sum(i*v for i,v in enumerate(h))/n:.1f}（原图后压暗）")

    def build(sx, sy):
        img = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
        tot = sum(sz + g for _, sz, g in lines)
        y = (H - tot) / 2 + sy
        for txt, sz, gap in lines:
            y += gap * gap_scale
            f = ImageFont.truetype(FONT, sz, index=3)
            w = d.textlength(txt, font=f); x = (W - w) / 2 + sx
            for dx, dy in [(0,3),(3,0),(0,-3),(-3,0),(2,2),(-2,2),(2,-2),(-2,-2)]:
                d.text((x+dx, y+dy), txt, font=f, fill=(0, 0, 0, 205))
            d.text((x, y), txt, font=f, fill=(252, 251, 247, 255))
            y += sz
        return img

    sx = sy = 0
    for _ in range(6):                       # textlength 是前进宽度，绘制有 side bearing，要迭代
        img = build(sx, sy); b = img.split()[3].getbbox()
        ex, ey = W/2 - (b[0]+b[2])/2, H/2 - (b[1]+b[3])/2
        if abs(ex) < 1 and abs(ey) < 1: break
        sx += ex; sy += ey
    Image.alpha_composite(base.convert('RGBA'), img).convert('RGB').save(out, quality=95)
    print(f"  ✓ {out}  bbox {b}  中心 ({(b[0]+b[2])//2}, {(b[1]+b[3])//2})  左右留白 {b[0]}/{W-b[2]}")


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='mode', required=True)
    c = sub.add_parser('cover')
    c.add_argument('--src', required=True); c.add_argument('--title', required=True)
    c.add_argument('--author', required=True); c.add_argument('--line')
    c.add_argument('--out', default='cover/封面.png'); c.add_argument('--plate', type=int, default=0)
    f = sub.add_parser('full')
    f.add_argument('--src', required=True); f.add_argument('--title', required=True)
    f.add_argument('--author', required=True)
    f.add_argument('--lines', nargs='+', required=True, help='按原文自然换行的各行')
    f.add_argument('--out', default='base/full_card.png')
    a = ap.parse_args()
    os.makedirs(os.path.dirname(a.out) or '.', exist_ok=True)
    if a.mode == 'cover':
        cover(a.src, a.title, a.author, a.line, a.out, a.plate)
    else:
        rows = [(a.title, 96, 0), (a.author, 46, 64)] + [(t, 52, 104 if i == 0 else 0) for i, t in enumerate(a.lines)]
        hcenter(a.src, rows, a.out)
