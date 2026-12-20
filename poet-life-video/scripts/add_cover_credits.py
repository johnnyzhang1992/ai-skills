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
import sys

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


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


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
    ap.add_argument("--bio-wrap", type=int, default=0, help="按此像素宽自动折行（词条式整段）")
    ap.add_argument("--bio-center", action="store_true", help="卡片内每行居中（默认左对齐＋内边距）")
    ap.add_argument("--bio-color", default="2E1F14", help="简介字色 RGB 十六进制，默认深墨")
    ap.add_argument("--card-pad", type=int, default=46, help="卡片左右内边距")
    ap.add_argument("--card-pad-v", type=int, default=0, help="卡片上下内边距，0=同左右")
    ap.add_argument("--card-radius", type=int, default=10)
    ap.add_argument("--card-alpha", type=int, default=255, help="卡片不透明度；要透出画面就降到 235 左右")
    ap.add_argument("--card-fill", default="F6F1E7", help="卡片底色 RGB 十六进制，默认米白")
    ap.add_argument("--plate-bleed", action="store_true", help="底衬左缘出画，只留右边界")
    ap.add_argument("--plate-feather", type=int, default=2, help="底衬羽化像素；给 28–40 就变成柔光、看不出矩形")
    ap.add_argument("--plate", type=int, default=0, help="纸底衬透明度 0=不加，建议 190–215")
    ap.add_argument("--series", default="",
                    help="主标题**右侧**的一列竖排，如 \"诗人传|其二\"（| 之间留一道空隙）；"
                         "字号取 --series-size，顶端与主标题对齐")
    ap.add_argument("--series-size", type=int, default=0, help="默认 = --size 的 24%%")
    ap.add_argument("--series-gap", type=int, default=0, help="组间空隙，默认 = 字距的 0.6")
    ap.add_argument("--measure", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args()
    _given = set()
    for tok in sys.argv[1:]:
        if tok.startswith("--"):
            _given.add(tok.lstrip("-").replace("-", "_"))
    for fld in ("bio_size", "bio_step", "card_pad", "card_pad_v",
                "bio_top", "card_fill", "card_radius", "bio_color"):
        # 只有命令行里真出现过的才算用户显式指定，否则一律走 info_style 的共享值
        setattr(a, fld + "_set", fld in _given)

    if a.measure:
        print(f"主体顶端 y≈{measure(a.image)}")
        return

    base = Image.open(a.image).convert("RGB")
    W, H = base.size
    cols = [c.strip() for c in a.cols.split(",") if c.strip()]
    cs = columns(a.title, cols, a.size, a.step, a.right, a.top,
                 a.sub_size, a.sub_step, a.sub_gap, a.sub_drop, W)
    if a.series:
        # 主标题右侧再加一列「诗人传／其二」。现有 columns() 只往左排，
        # 这列要往右，所以单独算：右边缘紧贴标题右缘再往右让 34px。
        ssz = a.series_size or max(28, int(a.size * 0.24))
        sstep = ssz + max(8, int(ssz * 0.22))
        ft = kaiti(a.size)
        tw = max(ft.getbbox(c)[2] - ft.getbbox(c)[0] for c in a.title)
        # 右缘留白：56 太贴边（2026-12-20《王维》用户反馈），加倍到 112
        sx_right = min(W - 112, W - a.right + tw + 34 + ssz)
        fs = kaiti(ssz)
        for grp in [g for g in a.series.split("|") if g]:
            w = max(fs.getbbox(ch)[2] - fs.getbbox(ch)[0] for ch in grp)
            cs.append((grp, ssz, sstep, sx_right, a.top))
            sx_right -= w + (a.series_gap or int(sstep * 0.6))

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
    # 底部简介卡片：与正文卡片共用 info_style 的常量，保证同一支片子里两种卡片同尺寸同位置
    if a.bio:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from info_style import CARD_W_RATIO, CARD_SIZE, CARD_PAD, CARD_PAD_V, CARD_BOTTOM
        from info_style import CARD_FILL, CARD_INK, CARD_LINE_GAP, CARD_RADIUS
        if not a.bio_size_set:
            a.bio_size = CARD_SIZE
        if not a.bio_step_set:
            a.bio_step = CARD_SIZE + CARD_LINE_GAP
        if not a.card_pad_set:
            a.card_pad = CARD_PAD
        if not a.card_pad_v_set:
            a.card_pad_v = CARD_PAD_V
        if not a.card_fill_set:
            a.card_fill = "%02X%02X%02X" % CARD_FILL[:3]
        if not a.card_radius_set:
            a.card_radius = CARD_RADIUS
        if not a.bio_color_set:
            a.bio_color = "%02X%02X%02X" % CARD_INK
        lines = [x.strip() for x in a.bio.split("|") if x.strip()]
        if a.bio_wrap:                      # 按像素宽自动折行，排成词条式一整段
            f0 = kaiti(a.bio_size)
            dt = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
            text = "".join(lines)
            STOP = "，。、；：）」"
            wrapped, cur, last_stop = [], "", -1
            for i, ch in enumerate(text):
                if dt.textlength(cur + ch, font=f0) > a.bio_wrap and cur:
                    # 优先退到最近的标点后断行，避免把「字太白」切成「字太／白」
                    if last_stop > len(cur) - 5:
                        cut = last_stop + 1
                    else:
                        cut = len(cur)
                    wrapped.append(cur[:cut].rstrip())
                    cur = (cur[cut:] + ch).lstrip("，。、；：）")
                    last_stop = -1
                else:
                    cur += ch
                if ch in STOP:
                    last_stop = len(cur) - 1
            if cur:
                wrapped.append(cur)
            # 收尾标点不许落行首：把行首的「」』）》，。、；：」挪回上一行末尾。
            # 实测「被世人尊为『诗圣』」会把 』 折到下一行开头，读起来像排版错误。
            CLOSE = "」』）》），。、；：！？"
            fixed = []
            for seg in wrapped:
                # 可能要挪不止一个字符：实测会同时出现「」，」两个收尾标点连在行首，
                # 单次挪动只处理一个，第二个还留在行首。用 while 挪干净。
                while fixed and seg and seg[0] in CLOSE:
                    fixed[-1] += seg[0]
                    seg = seg[1:]
                if seg:
                    fixed.append(seg)
            lines = fixed
        fonts = [kaiti(a.bio_size if i == 0 else a.bio_size - 4) for i in range(len(lines))]
        widths = [ImageDraw.Draw(Image.new("RGBA", (1, 1))).textlength(t, font=f)
                  for t, f in zip(lines, fonts)]
        padh, padv = a.card_pad, a.card_pad_v or a.card_pad
        n = len(lines)
        body = a.bio_step * (n - 1) + a.bio_size
        cardw = int(max(widths)) + 2 * padh
        cardh = body + 2 * padv
        x0 = (W - cardw) // 2                       # 水平居中
        # 下缘对齐正文卡片：折完行知道真实高度了，再反推顶端。
        # 之前在折行前算，行数未知，算出来差一整行。
        y0 = a.bio_top if a.bio_top_set else int(H * CARD_BOTTOM) - cardh
        card = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(card).rounded_rectangle(
            (x0, y0, x0 + cardw, y0 + cardh), radius=a.card_radius,
            fill=rgb(a.card_fill) + (a.card_alpha,))
        out = Image.alpha_composite(out, card)       # 不模糊：边缘干净利落

        tx = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dt = ImageDraw.Draw(tx)
        for i, (t, f, w) in enumerate(zip(lines, fonts, widths)):
            y = y0 + padv + i * a.bio_step
            if a.bio_center:
                x = x0 + (cardw - w) / 2             # 行内居中
            else:
                x = x0 + padh
            dt.text((x, y), t, font=f, fill=rgb(a.bio_color) + (255,))
        out = Image.alpha_composite(out, tx)
        print(f"卡片 x {x0}–{x0 + cardw}（居中）y {y0}–{y0 + cardh}｜"
              f"内边距 {padh}/{padv}｜最宽行 {int(max(widths))} px")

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
          f" → {'✓' if not cols else ('✓' if cs[-1][3] - max(f.getbbox(c)[2]-f.getbbox(c)[0] for f in [kaiti(a.sub_size)] for c in cols[-1]) >= 130 else '⚠ 太靠边')}")


if __name__ == "__main__":
    main()