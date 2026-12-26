#!/usr/bin/env python3
"""封面与尾帧全文卡——PIL 本地合成，0 积分。

  python3 make_cards.py cover  --src imgs/f2.jpg --title 长相思·山一程 --author 清·纳兰性德 --line 夜深千帐灯 --out cover/封面.png
  python3 make_cards.py full   --src imgs/f4.jpg --title 长相思·山一程 --author 纳兰性德〔清代〕 --lines 山一程，水一程，身向榆关那畔行， 夜深千帐灯。 ...

封面：底**不要压太暗**（保住它被选中的理由），右上竖版标题+作者，可选左下一句诗。
尾帧：底压到亮度 ~40，正文横排居中、按原文自然换行，整块迭代居中到 (540,960)。
"""
import argparse, re, os
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont
from make_layers import text_layer, FONT

W, H = 1080, 1920


def darken(src, bright, sat=0.85, blur=1.2):
    im = Image.open(src).convert('RGB')
    im = ImageEnhance.Brightness(im).enhance(bright)
    im = ImageEnhance.Color(im).enhance(sat)
    return im.filter(ImageFilter.GaussianBlur(blur))


def cover(src, title, author, line=None, out='cover.png', plate=0, dynasty=None,
          title_size=108, bright=0.66, ink=False, line_top=None,
          shadow_alpha=175, shadow_blur=7, stroke=0, line_size=48, sub_gap=62,
          layer_out=None):  # 诗句字身 80→48（2026-12-24《无题》用户定：以后统一 48）
    """右上竖版：标题 108/116 右190 顶200；作者 62/68 右398 低56；诗句 80/88 左下。

    诗句含「，」时自动拆两列（对句），列距 23；并按字数反算 top，
    保证墨迹底 ≤1287（避开平台左下角时长角标）。
    """
    # 硬校验：朝代+姓名混排进 --author 会落到 else 分支（顶256≈标题顶），
    # 造成「作者偏上」——《登鹳雀楼》实测踩坑，用户三轮退回。规范只有一条路。
    if dynasty is None and author and ('·' in author or '・' in author):
        raise SystemExit('✗ --author 混入了间隔号（如「唐代·王之涣」）。'
                         '必须分开传：--dynasty 唐代 --author 王之涣，'
                         '否则走不到定稿坐标分支（朝代顶250/姓名顶372）。见 references/subtitle-cover.md 封面定稿坐标表。')
    base = darken(src, bright, 0.88, 0.8)        # 只压 1/3，保住灯海/主体
    ts = title_size
    cols = [(title, 190, ts, ts + 8, 200)]
    # 作者列与标题列的视觉间隙：定稿原为 ~124px，用户嫌远（2026-12-19《茅屋》），砍半到 62；
    # 2026-12-23《归园田居》再收紧 → --sub-gap 参数化（默认 62 不变）
    ar = 190 + ts + sub_gap
    if dynasty:
        # 朝代小字在上（46/52 顶250），姓名在下（62/68 顶372），同一竖列，不加括号
        cols += [(dynasty, ar + 8, 46, 52, 250), (author, ar, 62, 68, 336)]  # 姓名顶 372→336：与朝代小字间隙 76px 太远（2026-12-24《渔翁》用户指出），收到 40px  # 朝代右缘内收 8＝(62-46)/2，两列中心轴对齐：right 是距右缘距离，小字要＋(62-46)/2 才左移共轴（2026-12-23《梅花》两次返工）
    else:
        cols.append((author, ar, 62, 68, 256))
    if line:
        # 三条安全线取最严的：9:16 底部 UI ≤1536 ／ 3:4 裁切 ≤1427 ／ 左下时长角标 ≤1287
        parts = [x for x in re.split(r'[，、；]', line) if x.strip()]
        if len(parts) > 1:
            # 对句拆多列（最多 3 列），列距 103；竖排从右往左读，第一句在最右列。
            parts = parts[:3]
            # 封面诗句在**左下**（单列定稿 right=880 → x=120），不是右侧！
            n = max(len(x) for x in parts)
            lstep = int(round(line_size * 1.1))      # 80→88，与原定稿一致
            lpitch = int(round(line_size * 1.5))     # 80→120：白字＋描边＋描影墨幅约96，103列距会贴字（2026-12-23《归园田居》用户指出重叠）
            # 末字墨迹高不是 size——楷体含下空，实测约 1.4×size
            top = 1287 - ((n - 1) * lstep + int(line_size * 1.4))
            top = max(top, 200 + ts + 40)        # 别顶到标题
            if line_top is not None:
                # 底图左下被主体占住时（如《山中雪后》f1 的屋舍，落点暗区 18.3%），
                # 把诗句整体上移题到山上空——实测暗区降到 12.3%，墨迹底 839 远离安全线。
                top = line_top
            # 竖排从右往左读：第一句必须在右列。整块左缘仍贴 x=120（单列定稿 right=880），
            # 所以第二句占 right=880（最左），第一句占 right=777（它右边）。
            for i, x in enumerate(reversed(parts)):
                cols.append((x, 880 - i * lpitch, line_size, lstep, top))
        else:
            cols.append((line, 880, line_size, int(round(line_size * 1.1)), 800))
    # 雪景/白墙/宣纸底：白字对比度只有 1.2–2.1:1（硬判据 4.5），必须改墨字＋白晕。
    kw = dict(color=(26, 26, 30, 255), shadow_color=(252, 251, 247)) if ink else {}
    if ink and (shadow_alpha, shadow_blur) == (175, 7):
        shadow_alpha = 150          # 墨字配白晕，150 够；再高白晕会吃掉雪面细节
    L = text_layer(cols, plate=plate, shadow_alpha=shadow_alpha,
                   shadow_blur=shadow_blur, stroke=stroke, **kw)   # 默认 175/7 定稿值；加粗被退回过
    if layer_out:
        L.save(layer_out)
        print(f"  ✓ {layer_out}  透明字层（与封面同坐标，供视频首帧叠字用）")
    res = Image.alpha_composite(base.convert('RGBA'), L).convert('RGB')
    res.save(out, quality=95)
    b = L.split()[3].getbbox()
    print(f"  ✓ {out}  字层 bbox {b}  墨迹底 {b[3]}（须 ≤1287 才避开角标）")
    # 同时导出平台 3:4 版：1080×1427，别让平台自己裁
    p34 = out.rsplit('.', 1)[0] + '-3x4.png'
    res.crop((0, 0, W, 1427)).save(p34, quality=95)
    print(f"  ✓ {p34}  1080×1427 平台尺寸")


def hcenter(src, lines, out='card.png', bright=0.30, sat=0.72, blur=1.4, gap_scale=1.0, ink=False):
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
            sc, tc = ((252, 251, 247, 150), (26, 26, 30, 255)) if ink else ((0, 0, 0, 205), (252, 251, 247, 255))
            for dx, dy in [(0,3),(3,0),(0,-3),(-3,0),(2,2),(-2,2),(2,-2),(-2,-2)]:
                d.text((x+dx, y+dy), txt, font=f, fill=sc)
            d.text((x, y), txt, font=f, fill=tc)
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
    c.add_argument('--dynasty', help='朝代小字冠于姓名上方（如 唐代）；不传则只排作者')
    c.add_argument('--title-size', type=int, default=108, help='标题字身，定稿 108')
    c.add_argument('--bright', type=float, default=0.66, help='底图压暗系数，亮底可提到 0.8')
    c.add_argument('--ink', action='store_true', help='墨字白晕——雪景/白墙/宣纸等亮底必用（白字对比度会掉到 1.2–2.1:1）')
    c.add_argument('--shadow-alpha', type=int, default=175,
                   help='描影不透明度。亮底白字要提到 255（配 --shadow-blur 3）')
    c.add_argument('--shadow-blur', type=int, default=7,
                   help='描影模糊半径。**亮底靠调小这个值，不是调大 alpha**——215/10 被退回过，糊')
    c.add_argument('--sub-gap', type=int, default=62, help='作者列与标题列间隙，定稿 62；《归园田居》用户要求更近用 36')
    c.add_argument('--stroke', type=float, default=0,
                   help='贴合笔画的等宽描边（亮底白字推荐 4）。优先用它，别用 --plate：'
                        'plate 是矩形，放大就是一块灰板，还会把日头/月亮压暗')
    c.add_argument('--line-top', type=int, help='诗句竖排起始 y。默认按末字贴 1287 安全线倒推；左下被主体占住时上移题到天空/山肩')
    c.add_argument('--layer-out', help='另存透明字层 PNG（与封面同坐标）——视频开头用视频不用静态封面时，'
                                        '把字层 overlay 到视频前几秒，封面文案照样有（2026-12-26《竹石》用户要求）')
    c.add_argument('--line-size', type=int, default=48,
                   help='诗句字身，定稿 80；列距与末字墨迹底按它等比缩放（缩小后整块会变短）')
    f = sub.add_parser('full')
    f.add_argument('--src', required=True); f.add_argument('--title', required=True)
    f.add_argument('--author', required=True)
    f.add_argument('--lines', nargs='+', required=True, help='按原文自然换行的各行')
    f.add_argument('--out', default='base/full_card.png')
    f.add_argument('--ink', action='store_true', help='墨字白晕，亮底必用')
    f.add_argument('--title-size', type=int, default=96, help='尾帧标题字身，默认 96；长诗可降到 84')
    f.add_argument('--line-size', type=int, default=52, help='正文字身，默认 52；20+ 行的歌行体降到 40 左右')
    f.add_argument('--line-gap', type=int, default=0, help='行间额外空隙，默认 0（行距=字身）')
    f.add_argument('--stanza-after', type=int, nargs='*', default=[],
                   help='在第几行（从 1 数）后加段间空隙，如 --stanza-after 5 10 18')
    f.add_argument('--bright', type=float, default=0.30,
                   help='底图压暗系数；墨字亮底卡要提到 0.85–1.0（2026-12-23《梅花》雪景）')
    a = ap.parse_args()
    os.makedirs(os.path.dirname(a.out) or '.', exist_ok=True)
    if a.mode == 'cover':
        cover(a.src, a.title, a.author, a.line, a.out, a.plate, a.dynasty,
          title_size=a.title_size, bright=a.bright, ink=a.ink, line_top=a.line_top,
          line_size=getattr(a, 'line_size', 80),
          shadow_alpha=a.shadow_alpha, shadow_blur=a.shadow_blur, stroke=a.stroke,
          layer_out=a.layer_out)
    else:
        rows = [(a.title, a.title_size, 0), (a.author, 46, 64)]
        for i, t in enumerate(a.lines):
            # gap 画在本行之前；「第 N 行后分段」＝本行 0-based 下标 i==N 时加空隙
            gap = 104 if i == 0 else a.line_gap + (40 if i in a.stanza_after else 0)
            rows.append((t, a.line_size, gap))
        hcenter(a.src, rows, a.out, bright=a.bright, ink=a.ink)
