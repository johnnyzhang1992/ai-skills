#!/usr/bin/env python3
"""封面题字：主标题 + 多列小字（字 / 号 / 世称），竖排从右往左。

传统格式本就是多列短句并排，比把「字太白号青莲居士世称诗仙」挤成一列好读。

用法：
    python3 -m scripts.add_cover_credits 封面.png --out 封面-题字.png \\
        --title 李白 --cols "字太白,号青莲居士,世称诗仙" --ink

    --measure 只量主体顶端（题字要避开它），不写字。

字号自查：末字底 = 顶 + 字距×(N−1) + 字身。主标题别超过 1150，
小字列的末字底别撞上 --measure 量出来的那条线。
"""
from __future__ import annotations

import argparse
import glob
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont


_KAI_CACHE = {}


def _has_cjk(f, probe="李白诗仙当涂") -> bool:
    """子集字体（如 FontServices/…/Subsets/Kaiti.ttc）名字也叫 Kaiti SC，
    但缺中文字形——画出来是**全透明**，不报错、不警告，成品直接没字。
    必须用 getmask 验一遍，光看 getbbox 也会被空框骗过。"""
    try:
        m = f.getmask(probe)
        return m is not None and max(m) > 0
    except Exception:
        return False


def kaiti(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    if size in _KAI_CACHE:
        return _KAI_CACHE[size]
    pats = ["/System/Library/AssetsV2/com_apple_MobileAsset_Font*/**/Kaiti.ttc",
            "/System/Library/AssetsV2/com_apple_MobileAsset_Font*/*/AssetData/Kaiti.ttc"]
    seen = []
    for pat in pats:
        seen += glob.glob(pat, recursive=True)
    for p in sorted(set(seen)):
        for idx in ((3, 5, 0) if bold else (0, 3)):
            try:
                f = ImageFont.truetype(p, size, index=idx)
            except OSError:
                continue
            if "Kaiti" in " ".join(f.getname()) and _has_cjk(f):
                _KAI_CACHE[size] = f
                return f
    raise SystemExit("找不到能渲染中文的 Kaiti——检查 /System/Library/AssetsV2/"
                     "com_apple_MobileAsset_Font*/ 下是否装了「楷体」字体包")


def columns(title, cols, size, step, right, top, sub_size, sub_step, sub_gap, sub_drop, W):
    """算出每列的 (文字, 字号, 字距, 右边缘x, 顶端y)。主标题最右，小字依次往左。"""
    out = [(title, size, step, W - right, top)]
    ft = kaiti(size)
    wmax = max(ft.getbbox(c)[2] - ft.getbbox(c)[0] for c in title)
    x = W - right - wmax - sub_gap
    for c in cols:
        f = kaiti(sub_size)
        out.append((c, sub_size, sub_step, x, top + sub_drop))
        w = max(f.getbbox(ch)[2] - f.getbbox(ch)[0] for ch in c)
        x -= w + sub_gap
    return out


def paint(img_cols, layer, fill, alpha=None, blur=0):
    """画完自检：整层全透明就报错，别让成品静默没字。"""
    """把若干竖排列画进一个透明层。fill 是 (r,g,b[,a])；alpha 覆盖透明度。"""
    d = ImageDraw.Draw(layer)
    for text, size, step, x_right, top in img_cols:
        ft = kaiti(size)
        wmax = max(ft.getbbox(c)[2] - ft.getbbox(c)[0] for c in text)
        colx = x_right - wmax
        y = top
        col = fill if alpha is None else fill[:3] + (alpha,)
        for ch in text:
            bb = ft.getbbox(ch)
            cx = colx + (wmax - (bb[2] - bb[0])) / 2 - bb[0]
            d.text((cx, y), ch, font=ft, fill=col)
            y += step


def measure(path, x0=None, x1=None, lo=520, hi=980):
    """第一条「连续 25 px 暗于 120」的线 = 主体顶端。
    判据必须用暗像素——行均值会把天空的蓝白渐变误判成实景。"""
    g = Image.open(path).convert("L")
    W, H = g.size
    px = g.load()
    x0 = x0 if x0 is not None else int(W * 0.40)
    x1 = x1 if x1 is not None else int(W * 0.78)
    for y in range(lo, hi, 3):
        run = 0
        for x in range(x0, x1):
            run = run + 1 if px[x, y] < 120 else 0
            if run >= 25:
                return y
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--title", required=True)
    ap.add_argument("--cols", default="", help="逗号分隔，从右往左：字太白,号青莲居士,世称诗仙")
    ap.add_argument("--size", type=int, default=200)
    ap.add_argument("--step", type=int, default=216)
    ap.add_argument("--right", type=int, default=200)
    ap.add_argument("--top", type=int, default=190)
    ap.add_argument("--sub-size", type=int, default=48)
    ap.add_argument("--sub-step", type=int, default=56)
    ap.add_argument("--sub-gap", type=int, default=44)
    ap.add_argument("--sub-drop", type=int, default=30)
    ap.add_argument("--ink", action="store_true", help="墨字白晕——字区灰度均值 >150 就该开")
    ap.add_argument("--shadow-alpha", type=int, default=215)
    ap.add_argument("--shadow-blur", type=int, default=9)
    ap.add_argument("--bio", default="", help="底部简介块，用 | 分行，如 \"字太白，号青莲居士|世称诗仙|701—762 · 唐\"")
    ap.add_argument("--bio-top", type=int, default=1330)
    ap.add_argument("--bio-size", type=int, default=52)
    ap.add_argument("--bio-step", type=int, default=74)
    ap.add_argument("--bio-margin", type=int, default=90)
    ap.add_argument("--bio-ink", action="store_true", help="简介用墨字白晕（亮底）；默认白字黑描影（暗底）")
    ap.add_argument("--plate-bleed", action="store_true", help="底衬左缘出画，只留右边界")
    ap.add_argument("--plate-feather", type=int, default=2, help="底衬羽化像素；给 28–40 就变成柔光、看不出矩形")
    ap.add_argument("--plate", type=int, default=0, help="纸底衬透明度 0=不加，建议 190–215")
    ap.add_argument("--measure", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args()

    if a.measure:
        print(f"主体顶端 y≈{measure(a.image)}")
        return

    base = Image.open(a.image).convert("RGB")
    W, H = base.size
    cols = [c.strip() for c in a.cols.split(",") if c.strip()]
    cs = columns(a.title, cols, a.size, a.step, a.right, a.top,
                 a.sub_size, a.sub_step, a.sub_gap, a.sub_drop, W)

    # 底：亮底用白晕，暗底用黑描影
    under = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if a.ink:
        paint(cs, under, (255, 255, 253), alpha=250)
        under = under.filter(ImageFilter.GaussianBlur(4))
        text_fill = (30, 27, 24)
    else:
        paint(cs, under, (0, 0, 0), alpha=a.shadow_alpha)
        under = under.filter(ImageFilter.GaussianBlur(a.shadow_blur))
        text_fill = (252, 251, 247)

    over = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    paint(cs, over, text_fill)

    if over.split()[3].getextrema()[1] == 0:
        raise SystemExit("字层全透明——字体没有中文字形，成品会一个字都没有")
    out = Image.alpha_composite(base.convert("RGBA"), under)
    out = Image.alpha_composite(out, over)
    # 底部简介块：横排，可加米白纸底衬
    if a.bio:
        lines = [x.strip() for x in a.bio.split("|") if x.strip()]
        if a.plate:
            pl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            f0 = kaiti(a.bio_size)
            wmax = max(ImageDraw.Draw(pl).textlength(t, font=f0) for t in lines)
            x0 = -40 if a.plate_bleed else a.bio_margin
            y0 = a.bio_top - 34
            y1 = a.bio_top + a.bio_step * (len(lines) - 1) + a.bio_size + 30
            x1 = x0 + wmax + (44 if a.plate_bleed else 68)
            ImageDraw.Draw(pl).rounded_rectangle(
                (x0, y0, x1, y1), radius=22, fill=(246, 241, 231, a.plate))
            out = Image.alpha_composite(out, pl.filter(ImageFilter.GaussianBlur(a.plate_feather)))
        bl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        db = ImageDraw.Draw(bl)
        for i, t in enumerate(lines):
            f = kaiti(a.bio_size if i == 0 else a.bio_size - 6)
            y = a.bio_top + i * a.bio_step
            if a.bio_ink:
                hs = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                ImageDraw.Draw(hs).text(((42 if a.plate_bleed else a.bio_margin) + 2, y + 2), t, font=f, fill=(0, 0, 0, 235))
                bl = Image.alpha_composite(bl, hs.filter(ImageFilter.GaussianBlur(7)))
                db = ImageDraw.Draw(bl)
                db.text((max(a.bio_margin, 40) if not a.plate_bleed else 40, y), t, font=f, fill=(30, 27, 24, 255))
            else:
                hs = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                ImageDraw.Draw(hs).text(((42 if a.plate_bleed else a.bio_margin) + 2, y + 2), t, font=f, fill=(0, 0, 0, 240))
                bl = Image.alpha_composite(bl, hs.filter(ImageFilter.GaussianBlur(8)))
                db = ImageDraw.Draw(bl)
                db.text((max(a.bio_margin, 40) if not a.plate_bleed else 40, y), t, font=f, fill=(252, 251, 247, 255))
        out = Image.alpha_composite(out, bl)

    outp = a.out or os.path.splitext(a.image)[0] + "-题字.png"
    out.convert("RGB").save(outp)

    end_main = a.top + a.step * (len(a.title) - 1) + a.size
    ends = [a.top + a.sub_drop + a.sub_step * (len(c) - 1) + a.sub_size for c in cols] or [0]
    m = measure(a.image)
    print(f"写出 {outp}")
    print(f"主标题「{a.title}」末字底 y={end_main}（占高 {end_main/H*100:.1f}%）")
    if cols:
        print(f"小字最长列末字底 y={max(ends)}（占高 {max(ends)/H*100:.1f}%）")
    print(f"主体顶端 y≈{m} → 小字{'✓ 避开' if max(ends) < m else '✗ 撞上，缩字号或上移'}")
    print(f"最左一列右边缘 x={cs[-1][3]}，需 ≥130（视频号按钮压右侧约 8%）"
          f" → {'✓' if cs[-1][3] - max(f.getbbox(c)[2]-f.getbbox(c)[0] for f in [kaiti(a.sub_size)] for c in cols[-1]) >= 130 else '⚠ 太靠边'}")


if __name__ == "__main__":
    main()