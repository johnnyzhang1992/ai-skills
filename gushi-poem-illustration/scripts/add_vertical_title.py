#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""后期题字：给成图右上角竖排加一句诗（生成时不要带字，这一步在出图之后做）。

用法：
  python3 add_vertical_title.py 图.png --line 独怜幽草涧边生
  python3 add_vertical_title.py 图.pdf 2>/dev/null || true
  python3 add_vertical_title.py 目录/ --map map.tsv          # 每张一行：文件名<TAB>诗句
  python3 add_vertical_title.py 图.png --line 舟自横 --size 70 --step 78 --bold

map.tsv 示例（文件名与诗句之间一个 tab）：
  滁州西涧-帧一-幽草.png	独怜幽草涧边生
  滁州西涧-帧二-黄鹂.png	上有黄鹂深树鸣

默认值按 1080×1920 竖版调好（《滁州西涧》实测）：
  楷体 SC Bold、字身 70、字距 78、右边距 58、首字顶端 70、描影模糊 7px。

只做右上一列，不压主体：出图时就把右上留空（天、云、远山），题字才不糊在树上。
"""
import argparse
import glob
import os
import sys

from PIL import Image, ImageDraw, ImageFont, ImageFilter

# macOS 上楷体的位置（AssetsV2 随系统版本变，按文件名搜一遍）
FONT_CANDIDATES = [
    '/System/Library/Fonts/Supplemental/Kaiti.ttc',
    '/Library/Fonts/Kaiti.ttc',
]
FONT_GLOBS = [
    '/System/Library/AssetsV2/com_apple_MobileAsset_Font*/**/Kaiti.ttc',
]
# Kaiti.ttc 里的 face：0=Kaiti SC Regular, 1=STKaiti, 2=Kaiti TC, 3=Kaiti SC Bold, 5=Kaiti SC Black
BOLD_INDEX, REGULAR_INDEX = 3, 0


def find_font():
    for p in FONT_CANDIDATES:
        if os.path.exists(p):
            return p
    for pat in FONT_GLOBS:
        hits = sorted(glob.glob(pat, recursive=True))
        if hits:
            return hits[0]
    sys.exit('找不到楷体（Kaiti.ttc）。可从「字体册」安装楷体-简后重试。')


def vertical_title(base, line, font_path, size, step, right, top, index,
                   shadow_alpha=175, shadow_blur=7, color=(252, 251, 247, 255),
                   sub=None, sub_size=44, sub_step=50, sub_gap=55, sub_drop=40):
    """把 line 逐字竖排在右上角，返回新图（RGB）。

    sub 不为空时走「标题两列」模式：line 在右列，sub（朝代·作者）在左列，
    两列水平相距 sub_gap，左列顶端比右列低 sub_drop 像素、字号更小、颜色略淡。
    """
    W, H = base.size
    font = ImageFont.truetype(font_path, size, index=index)
    # 一列字的宽度取最宽那个字，让整列在一条竖线上居中
    wmax = max(font.getbbox(c)[2] - font.getbbox(c)[0] for c in line)
    colx = W - right - wmax

    shadow = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    ds = ImageDraw.Draw(shadow)
    layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    dl = ImageDraw.Draw(layer)

    def put(fnt, text, cx, cy, sa, col, blur_target_draw, blur_target_layer):
        wm = max(fnt.getbbox(c)[2] - fnt.getbbox(c)[0] for c in text)
        y = cy
        for c in text:
            bb = fnt.getbbox(c)
            x = cx + (wm - (bb[2] - bb[0])) / 2 - bb[0]
            blur_target_draw.text((x, y), c, font=fnt, fill=(0, 0, 0, sa))
            blur_target_layer.text((x, y), c, font=fnt, fill=col)
            y += (step if fnt is font else sub_step)

    put(font, line, colx, top, shadow_alpha, color, ds, dl)
    if sub:
        sub_font = ImageFont.truetype(font_path, sub_size, index=index)
        sub_right = right + wmax + sub_gap
        sub_w = max(sub_font.getbbox(c)[2] - sub_font.getbbox(c)[0] for c in sub)
        sub_x = W - sub_right - sub_w
        put(sub_font, sub, sub_x, top + sub_drop,
            int(shadow_alpha * 0.86), (240, 238, 230, 235), ds, dl)

    shadow = shadow.filter(ImageFilter.GaussianBlur(shadow_blur))
    out = base.convert('RGBA')
    out = Image.alpha_composite(out, shadow)
    out = Image.alpha_composite(out, layer)
    return out.convert('RGB')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('target', help='图片或目录')
    ap.add_argument('--line', help='竖排的诗句，一句')
    ap.add_argument('--map', help='TSV：文件名<TAB>诗句（给目录用时）')
    ap.add_argument('--out-dir', help='输出目录，默认与输入同目录')
    ap.add_argument('--suffix', default='-题字')
    ap.add_argument('--size', type=int, default=80, help='字身像素（正文默认 80；封面标题走 --cover）')
    ap.add_argument('--step', type=int, default=88, help='字距像素（正文默认 88）')
    ap.add_argument('--right', type=int, default=140, help='距右边缘像素（手机端安全值，右侧要给视频号按钮让出 ≥130 px）')
    ap.add_argument('--top', type=int, default=250, help='首字顶端像素（正文默认 250，七言末字底落在 858 px）')
    ap.add_argument('--cover', action='store_true',
                    help='封面标题屏参数：108／116 号字，右 190 顶 200（封面字号大、位置更靠左更靠下，已定稿）')
    ap.add_argument('--regular', action='store_true', help='用楷体常规（默认粗体，暗底更清楚）')
    ap.add_argument('--font', help='直接指定字体文件')
    ap.add_argument('--sub', help='标题两列模式：左列写朝代·作者，如「唐·李商隐」')
    ap.add_argument('--sub-size', type=int, default=44, help='左列字身（默认 44）')
    ap.add_argument('--sub-gap', type=int, default=None, help='两列水平间距（正文默认 55、封面 100）')
    ap.add_argument('--sub-drop', type=int, default=None, help='左列比右列低多少（正文默认 40、封面 56）')
    args = ap.parse_args()

    # 封面标题屏的定稿参数：字更大、位置更靠左更靠下
    if args.cover:
        args.size, args.step = 108, 116
        args.right, args.top = 190, 200
        if args.sub_size == 44:
            args.sub_size = 62
        if args.sub_gap is None:
            args.sub_gap = 100
        if args.sub_drop is None:
            args.sub_drop = 56
    else:
        if args.sub_gap is None:
            args.sub_gap = 55
        if args.sub_drop is None:
            args.sub_drop = 40

    font_path = args.font or find_font()
    index = REGULAR_INDEX if args.regular else BOLD_INDEX

    jobs = []
    if os.path.isdir(args.target):
        if not args.map:
            sys.exit('目录模式需要 --map map.tsv（文件名<TAB>诗句）')
        pairs = {}
        for ln in open(args.map, encoding='utf-8'):
            ln = ln.rstrip('\n')
            if not ln or ln.startswith('#'):
                continue
            fn, _, text = ln.partition('\t')
            pairs[fn.strip()] = text.strip()
        for fn, text in pairs.items():
            p = os.path.join(args.target, fn)
            if not os.path.exists(p):
                print('缺图：', p)
                continue
            jobs.append((p, text))
    else:
        if not args.line:
            sys.exit('单图模式需要 --line')
        jobs.append((args.target, args.line))

    for src, text in jobs:
        im = Image.open(src)
        res = vertical_title(im, text, font_path, args.size, args.step,
                             args.right, args.top, index,
                             sub=args.sub, sub_size=args.sub_size,
                             sub_gap=args.sub_gap, sub_drop=args.sub_drop)
        d = args.out_dir or os.path.dirname(os.path.abspath(src))
        os.makedirs(d, exist_ok=True)
        stem, ext = os.path.splitext(os.path.basename(src))
        dst = os.path.join(d, f'{stem}{args.suffix}{ext}')
        res.save(dst)
        extra = f"（左列 {args.sub}）" if args.sub else ""
        print(f'{os.path.basename(dst)}  {res.size}  “{text}”{len(text)} 字{extra}')


if __name__ == '__main__':
    main()
