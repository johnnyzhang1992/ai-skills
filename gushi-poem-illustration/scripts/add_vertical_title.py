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

默认值按 1080×1920 竖版定稿（《西南行》实测，手机端安全区）：
  楷体 SC Bold、字身 80、字距 88、右边距 140、首字顶端 250、描影模糊 7px
  → 七言末字底 858 px。封面标题用 --cover（108／116、右 190、顶 200）。
  末字底上限 1150：顶 + 字距×(N-1) + 字身。

右距 140 是手机端的硬要求（右侧要给视频号按钮列留 ≥130 px），不是审美选择。
题字可选：天空带不足就不配，不要为塞字缩到 60 以下。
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
                   sub=None, sub_size=44, sub_step=None, sub_gap=55, sub_drop=40,
                   plate=0, plate_blur=24, plate_color=(20, 24, 28), plate_pad=26,
                   glow='dark'):
    """把 line 逐字竖排在右上角，返回新图（RGB）。

    sub 不为空时走「标题两列」模式：line 在右列，sub（朝代·作者）在左列，
    两列水平相距 sub_gap，左列顶端比右列低 sub_drop 像素、字号更小、颜色略淡。
    """
    W, H = base.size
    # 左列作者的字距必须按它自己的字身推，固定 50 会小于 62 号字，字与字叠在一起
    if sub_step is None:
        sub_step = int(round(sub_size * 1.1))
    font = ImageFont.truetype(font_path, size, index=index)
    # 一列字的宽度取最宽那个字，让整列在一条竖线上居中
    wmax = max(font.getbbox(c)[2] - font.getbbox(c)[0] for c in line)
    colx = W - right - wmax

    shadow = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    ds = ImageDraw.Draw(shadow)
    layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    dl = ImageDraw.Draw(layer)

    # glow='light' 是亮底用的反色模式：白晕垫底、字用墨色（技能里定的亮区规则）
    halo_rgb = (255, 255, 253) if glow == 'light' else (0, 0, 0)

    def put(fnt, text, cx, cy, sa, col, blur_target_draw, blur_target_layer):
        wm = max(fnt.getbbox(c)[2] - fnt.getbbox(c)[0] for c in text)
        y = cy
        for c in text:
            bb = fnt.getbbox(c)
            x = cx + (wm - (bb[2] - bb[0])) / 2 - bb[0]
            blur_target_draw.text((x, y), c, font=fnt, fill=halo_rgb + (sa,))
            blur_target_layer.text((x, y), c, font=fnt, fill=col)
            y += (step if fnt is font else sub_step)

    put(font, line, colx, top, shadow_alpha, color, ds, dl)
    if sub:
        sub_font = ImageFont.truetype(font_path, sub_size, index=index)
        sub_right = right + wmax + sub_gap
        sub_w = max(sub_font.getbbox(c)[2] - sub_font.getbbox(c)[0] for c in sub)
        sub_x = W - sub_right - sub_w
        sub_col = (60, 58, 54, 235) if glow == 'light' else (240, 238, 230, 235)
        put(sub_font, sub, sub_x, top + sub_drop,
            int(shadow_alpha * 0.86), sub_col, ds, dl)

    out = base.convert('RGBA')
    if plate > 0:
        # 底衬盖住所有字列（含左列作者），坐标不动，只垫一层淡暗底
        x0 = colx
        x1 = colx + wmax
        y1 = top + step * (len(line) - 1) + size
        if sub:
            sub_font = ImageFont.truetype(font_path, sub_size, index=index)
            sub_w = max(sub_font.getbbox(c)[2] - sub_font.getbbox(c)[0] for c in sub)
            sx = W - (right + wmax + sub_gap) - sub_w
            x0 = min(x0, sx)
            y1 = max(y1, top + sub_drop + sub_step * (len(sub) - 1) + sub_size)
        under = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(under).rounded_rectangle(
            [int(x0) - plate_pad, top - plate_pad, int(x1) + plate_pad, int(y1) + plate_pad],
            radius=28, fill=tuple(plate_color) + (int(plate),))
        out = Image.alpha_composite(out, under.filter(ImageFilter.GaussianBlur(plate_blur)))

    shadow = shadow.filter(ImageFilter.GaussianBlur(shadow_blur))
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
    ap.add_argument('--size', type=int, default=None, help='字身像素（正文默认 80、封面 108；显式传入则优先于 --cover）')
    ap.add_argument('--step', type=int, default=None, help='字距像素（正文默认 88、封面 116）')
    ap.add_argument('--right', type=int, default=None, help='距右边缘像素（正文默认 140、封面 190；手机端右侧要留 ≥130 px）')
    ap.add_argument('--top', type=int, default=None, help='首字顶端像素（正文默认 250、封面 200；显式传入则优先于 --cover）')
    ap.add_argument('--cover', action='store_true',
                    help='封面标题屏参数：108／116 号字，右 190 顶 200（封面字号大、位置更靠左更靠下，已定稿）')
    ap.add_argument('--regular', action='store_true', help='用楷体常规（默认粗体，暗底更清楚）')
    ap.add_argument('--font', help='直接指定字体文件')
    ap.add_argument('--ink', action='store_true',
                    help='亮底模式：墨色字配白晕。字区灰度 >150 时用，雪景、浅天亮底必用')
    ap.add_argument('--plate', type=int, default=0,
                    help='淡暗底衬的 alpha（0 关，72 左右合适）：压在深色窗棂、辣椒串等花底上时用')
    ap.add_argument('--plate-alpha', type=int, default=None, help='--plate 的别名')
    ap.add_argument('--sub', help='标题两列模式：左列写朝代·作者，如「唐·李商隐」')
    ap.add_argument('--sub-size', type=int, default=44, help='左列字身（默认 44）')
    ap.add_argument('--sub-gap', type=int, default=None, help='两列水平间距（正文默认 55、封面 100）')
    ap.add_argument('--sub-drop', type=int, default=None, help='左列比右列低多少（正文默认 40、封面 56）')
    ap.add_argument('--sub-step', type=int, default=None, help='左列字距（默认按左列字身的 1.1 倍自动推）')
    args = ap.parse_args()

    # 定稿参数按模式取默认值；显式传入的 --size/--step/--right/--top 一律优先，
    # 不要再无条件覆盖（早先的写法让 --cover --top 470 静默失效）
    body = dict(size=80, step=88, right=140, top=250, sub_size=44, sub_gap=55, sub_drop=40)
    cover = dict(size=108, step=116, right=190, top=200, sub_size=62, sub_gap=100, sub_drop=56)
    base_defaults = cover if args.cover else body
    args.size = args.size if args.size is not None else base_defaults['size']
    args.step = args.step if args.step is not None else base_defaults['step']
    args.right = args.right if args.right is not None else base_defaults['right']
    args.top = args.top if args.top is not None else base_defaults['top']
    if args.sub_size == 44:  # 用户没改过 sub-size，才用模式默认
        args.sub_size = base_defaults['sub_size']
    if args.sub_gap is None:
        args.sub_gap = base_defaults['sub_gap']
    if args.sub_drop is None:
        args.sub_drop = base_defaults['sub_drop']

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
        ink_kw = dict(glow='light', color=(28, 26, 24, 255)) if args.ink else {}
        res = vertical_title(im, text, font_path, args.size, args.step,
                             args.right, args.top, index,
                             sub=args.sub, sub_size=args.sub_size,
                             sub_gap=args.sub_gap, sub_drop=args.sub_drop,
                             **ink_kw)
        d = args.out_dir or os.path.dirname(os.path.abspath(src))
        os.makedirs(d, exist_ok=True)
        stem, ext = os.path.splitext(os.path.basename(src))
        dst = os.path.join(d, f'{stem}{args.suffix}{ext}')
        res.save(dst)
        extra = f"（左列 {args.sub}）" if args.sub else ""
        print(f'{os.path.basename(dst)}  {res.size}  “{text}”{len(text)} 字{extra}')


if __name__ == '__main__':
    main()
