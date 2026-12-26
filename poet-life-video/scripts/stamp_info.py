"""信息层样式规范 v2 —— 全片统一，不随内容跳档。

样式铁律：
  · 卡片宽度、字号、行距、位置、底衬色 —— 全片一个值，**不按需内容的长短变**。
    内容超了就删字，不许缩字号：缩字号会让翻页时字忽大忽小。
  · 行左对齐，卡片整体居中。短行浮在中间很难看。
  · 竖排名句字号只分两档（七言 64 / 五言 76），由句式定，不由屏定。
  · 符号前缀去掉——40 号字下 ◆◇ 占位且显杂，作品靠《》自识别，
    考据行用一条短横，转折行换朱红色而不是加符号。

文案铁律：
  · 每镜卡片 ≤4 行，每行 ≤18 字。
  · 行的类别要准：事 / 官职 / 作品 / 考据 / 转折，不混标。
"""
import os
import sys

import yaml
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageStat

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from add_cover_credits import kaiti

# ── 全片固定值 ──────────────────────────────────────────────
CARD_W_RATIO = 0.72      # 卡片宽 = 画面宽 × 0.72，固定
CARD_SIZE = 34           # 卡片字号，固定（叙述段字多，要比标签小）
CARD_STEP = 56           # 卡片行距，固定
CARD_PAD = 34
CARD_BOTTOM = 0.80       # 卡片下缘位置：留出底部 20% 给平台信息栏
# 视频号/抖音/小红书底部有标题＋账号＋进度条，约占画面 18–20%。
# 卡片下缘压在 0.955 就是贴底且会被 UI 盖住；0.80 换算到 1920 高是 y=1536。
CARD_FILL = (246, 241, 231, 224)
CARD_INK = (42, 31, 20)
CARD_NOTE = (96, 78, 58)  # 考据行略淡
CARD_TURN = (150, 52, 38)  # 转折行朱红

BADGE_SIZE = 38
QUOTE_RIGHT = 140
QUOTE_TOP = 250
QUOTE_FLOOR = 1120
QUOTE_GAP = 24

# 样式常量的唯一来源在 info_style.py —— 封面卡片与正文卡片必须同一套，
# 否则一支片子里出现两种卡片，看着像两个项目拼的。
from info_style import (BADGE_BOX_H, BADGE_X, BADGE_Y_RATIO, CARD_MAX_LINES,
                        CARD_PAD_V, NOPULL, PULL, QUOTE_INK, QUOTE_SHADOW,
                        QUOTE_SIZE, card_geom, quote_size)
from info_style import (CARD_BOTTOM, CARD_FILL, CARD_INK, CARD_NOTE, CARD_PAD,
                        CARD_SIZE, CARD_TURN, CARD_W_RATIO, BADGE_SIZE,
                        QUOTE_FLOOR, QUOTE_GAP, QUOTE_RIGHT, QUOTE_TOP)

CN = "零一二三四五六七八九"
MAX_LINES = 4
MAX_CHARS = 18


def fit_cover(src, W, H):
    """等比缩放后居中裁切到 W×H（cover）。

    绝不能用 resize((W,H)) —— 那是硬拉伸。出图比例与成片比例不一致时，
    人会变成细长条。1:1 拉到 9:16 是纵向 1.78 倍，一眼就穿帮。
    """
    im = Image.open(src).convert("RGB")
    w, h = im.size
    if (w, h) == (W, H):
        return im
    scale = max(W / w, H / h)
    nw, nh = round(w * scale), round(h * scale)
    im = im.resize((nw, nh), Image.LANCZOS)
    return im.crop(((nw - W) // 2, (nh - H) // 2, (nw - W) // 2 + W, (nh - H) // 2 + H))


def num(n):
    if isinstance(n, str):          # 「生」「身后」这类非年龄角标，原样输出
        return n
    n = int(n)
    if n < 10:
        return CN[n]
    if n == 10:
        return "十"
    if n < 20:
        return "十" + CN[n % 10]
    t, o = divmod(n, 10)
    return CN[t] + "十" + (CN[o] if o else "")


def compose(info):
    """卡片行：类别准确、每行 ≤18 字、总数 ≤4 行。"""
    rows = []
    for e in info.get("events") or []:
        rows.append(("事", e))
    for o in info.get("offices") or []:
        rows.append(("职", o))
    for w in info.get("works") or []:
        rows.append(("作", w))
    for t in info.get("notes") or []:
        rows.append(("注", t))
    if info.get("turn"):
        rows.append(("转", info["turn"]))
    # 超长先截提示，不缩字号
    over = [k for k, t in rows if len(t) > MAX_CHARS]
    out = [(k, t if len(t) <= MAX_CHARS else t[:MAX_CHARS - 1] + "…") for k, t in rows]
    return out[:MAX_LINES], over


def badge(canvas, probe, info):
    """角标：无底衬、白字加描影；文字在行框内垂直居中，上下留白相等。"""
    W, H = canvas.size
    age = info.get("age")
    # 数字年龄 → 「二十四岁」；「生」「身后」这类非年龄标记 → 直接挂在纪年后面，不补「岁」
    if age in (None, ""):
        txt = f"{info['year']} · {info['reign']}"
    elif isinstance(age, str):
        txt = f"{info['year']} · {info['reign']} · {age}"
    else:
        txt = f"{info['year']} · {info['reign']} · {num(age)}岁"
    f = kaiti(BADGE_SIZE)
    x, box_h = BADGE_X, BADGE_BOX_H
    y0 = int(H * BADGE_Y_RATIO)
    asc, desc = f.getmetrics()
    bb = f.getbbox(txt)
    th = bb[3] - bb[1]
    y = y0 + (box_h - th) / 2 - bb[1]          # 垂直居中：扣掉字体自带的上伸部
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((x + 2, y + 2), txt, font=f, fill=(0, 0, 0, 235))
    sh = sh.filter(ImageFilter.GaussianBlur(7))
    tx = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(tx).text((x, y), txt, font=f, fill=(252, 251, 247, 255))
    canvas.alpha_composite(sh)
    canvas.alpha_composite(tx)
    return canvas


def split_couplet(quotes):
    """七言一联拆成两列：右列上句、左列下句。
    挤成一列会把字号从 64 退到 40，全片竖排就又不统一了。"""
    out = []
    for q in quotes:
        if "，" in q:
            a, b = q.split("，", 1)
            if len(a) <= 9 and len(b) <= 9:
                out += [a, b]
                continue
        out.append(q)
    return out


def vquote(canvas, probe, quotes, src=""):
    """右上竖排：一联拆两列后，字号只按句式分档，全片一致。

    src 非空时在竖列右上方落一个小字出处。名句不是主角写的就必须标，
    否则观众当成主角自作——标在竖排旁边，比在卡片里补一句
    「那是杜甫写的，不是李白」干净（后者与卡片前半句重复）。
    """
    if not quotes:
        return canvas
    # quotes 写成单个字符串时，split_couplet 会逐字迭代、把「，」拆成两个空串，
    # 后面 max() 直接崩。统一规整成 list，并去掉句末句号（竖排不带标点）。
    if isinstance(quotes, str):
        quotes = [quotes]
    quotes = [q.strip().rstrip("。") for q in split_couplet(quotes) if q and q.strip()]
    if not quotes:
        return canvas
    W, H = canvas.size
    longest = max(len(q) for q in quotes)
    size = 76 if longest <= 6 else (64 if longest <= 8 else 56)
    step = size + 8
    while quotes and QUOTE_TOP + step * (longest - 1) + size > QUOTE_FLOOR:
        size -= 4
        step = size + 8
    f = kaiti(size)
    g = probe.convert("L")
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    tx = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ds, dt = ImageDraw.Draw(sh), ImageDraw.Draw(tx)
    x = W - QUOTE_RIGHT
    first_right = x                    # 右列（第一列）的右边缘，出处标在它上方
    for q in quotes:
        wmax = max(f.getbbox(c)[2] - f.getbbox(c)[0] for c in q)
        colx = x - wmax
        box = (colx - 10, QUOTE_TOP - 20, x + 10,
               QUOTE_TOP + step * (len(q) - 1) + size + 20)
        # 统一白字：深色木屋上墨字直接看不见（p5 实测），白字＋重描影在亮暗底都站得住
        y = QUOTE_TOP
        for c in q:
            bb = f.getbbox(c)
            cx = colx + (wmax - (bb[2] - bb[0])) / 2 - bb[0]
            ds.text((cx, y), c, font=f, fill=(0, 0, 0, 245))
            dt.text((cx, y), c, font=f, fill=(252, 251, 247, 255))
            y += step
        x = colx - QUOTE_GAP
    if src:
        fs = kaiti(max(28, size // 2))
        # 竖排从右往左读，出处要在第一列上方，读者先见作者再见句
        wq = max(f.getbbox(c)[2] - f.getbbox(c)[0] for c in quotes[0])
        sl = fs.getlength(src)
        sx = first_right - wq / 2 - sl / 2
        # 出处一长就往右顶出画外：《自京赴奉先县咏怀五百字》14 字实测被右边缘切掉。
        # 不缩字号，改成夹在画面安全区里（左右各留 56）。
        margin = 56
        if sx + sl > W - margin:
            sx = W - margin - sl
        if sx < margin:
            sx = margin
        sy = QUOTE_TOP - 54
        ds.text((sx + 2, sy + 2), src, font=fs, fill=(0, 0, 0, 235))
        dt.text((sx, sy), src, font=fs, fill=(252, 251, 247, 255))
    sh = sh.filter(ImageFilter.GaussianBlur(11))
    canvas.alpha_composite(sh)
    canvas.alpha_composite(tx)
    return canvas


def card(canvas, probe, rows):
    """卡片：一段叙述文案，按宽度自动折行。

    不再是「洛阳遇杜甫 / 同游梁宋 / — 同游还有高适」这种标签堆叠——
    那看着像表格，不像给人读的文案。
    """
    if not rows:
        return canvas
    W, H = canvas.size
    text = rows if isinstance(rows, str) else "".join(t for _, t in rows)
    size = CARD_SIZE
    f = kaiti(size)
    cardw = int(W * CARD_W_RATIO)
    inner = cardw - 2 * CARD_PAD
    def wrap(fnt):
        out, c = [], ""
        for ch in text:
            if fnt.getlength(c + ch) > inner and c:
                # 标点不落行首：挤进上一行，而不是丢弃。
                # 之前写成「遇到标点就把 cur 清空」，结果整段末尾的句号被吃掉了。
                if ch in PULL:
                    out.append(c + ch)
                    c = ""
                else:
                    out.append(c)
                    c = ch
            else:
                c += ch
        if c.strip():
            out.append(c)
        return out

    # 孤行：缩字号往往让末行更短（每行装得更多，尾巴反而更零）。
    # 改成试 ±3 号，挑「末行填得最满」的那一档。
    def score(sz):
        ft = kaiti(sz)
        ls = wrap(ft)
        if not ls or len(ls) > 6:
            return -1, None, None
        fill = ft.getlength(ls[-1]) / inner if len(ls) > 1 else 1.0
        return (fill if fill >= 0.45 else fill * 0.3), ls, ft
    best, lines, f = -1, wrap(f), f
    for cand in (size, size - 1, size + 1, size - 2, size + 2, size - 3, size + 3):
        sc, ls, ft = score(cand)
        if sc > best:
            best, lines, f, size = sc, ls, ft, cand
    step = size + 16
    _pad_v = CARD_PAD_V
    # 按墨迹包围盒算高度，不按行框——
    # draw.text 的 y 是「行框顶」，楷体 em 框上方有 ascent 余量、下方是 descent，
    # 两者不等，直接用 size 算会让视觉上边距明显大于下边距。
    b0 = f.getbbox(lines[0])
    b1 = f.getbbox(lines[-1])
    ink_h = (step * (len(lines) - 1)) + (b1[3] - b0[1])
    cardh = ink_h + 2 * _pad_v
    x = (W - cardw) // 2
    y1 = int(H * CARD_BOTTOM)
    y0 = y1 - cardh
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(lay).rounded_rectangle((x, y0, x + cardw, y1), radius=8,
                                          fill=CARD_FILL)   # 与封面卡片同一个底衬色
    canvas.alpha_composite(lay)
    d2 = ImageDraw.Draw(canvas)
    y_draw = y0 + CARD_PAD - b0[1]          # 让第一行的墨迹顶正好落在内边距线上
    for i, t in enumerate(lines):
        d2.text((x + CARD_PAD, y_draw + i * step), t, font=f, fill=CARD_INK)
    return canvas


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("storyboard")
    ap.add_argument("--root", default=None,
                    help="项目目录，默认取 storyboard.yaml 所在目录")
    ap.add_argument("--sheets", default="sheets", help="原图目录（相对 root）")
    ap.add_argument("--outdir", default="info", help="输出目录（相对 root）")
    ap.add_argument("--layers", default=None,
                    help="另存透明信息层到该目录，供 build_video 叠在推拉之上")
    a = ap.parse_args()

    d = yaml.safe_load(open(a.storyboard, encoding="utf-8"))
    root = os.path.abspath(a.root or os.path.dirname(os.path.abspath(a.storyboard)))
    out = os.path.join(root, a.outdir)
    os.makedirs(out, exist_ok=True)
    if not a.layers:
        a.layers = out + "-layers"      # 默认也产出层
    a.layers = a.layers if os.path.isabs(a.layers) else os.path.join(root, a.layers)
    os.makedirs(a.layers, exist_ok=True)
    for s in d["shots"]:
        src = os.path.join(root, a.sheets, f"w-{s['id']}.png")
        if not os.path.exists(src):
            src = os.path.join(root, a.sheets, f"{s['id']}.png")
        if not os.path.exists(src):
            print(f"  缺图 {s['id']}")
            continue
        rows = s["info"].get("text") or ""
        if not rows:
            rows, _ = compose(s["info"])
        # 信息层画在视频坐标系（1080×1920）上，独立成透明层。
        # 绝不能烤进原图——那样 zoompan 会连字一起缩放位移：
        # out 镜 z=1.10 时卡片下缘从 0.800 被推到 0.773，看着就是“偏上”。
        base = fit_cover(src, 1080, 1920)
        lay = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
        lay = badge(lay, base, s["info"])
        lay = vquote(lay, base, s["info"].get("quotes") or [], s["info"].get("qsrc") or "")
        lay = card(lay, base, rows)
        # 透明信息层（给 build_video 叠在推拉之上）＋ 压平预览（给人看）
        lay.save(os.path.join(a.layers if os.path.isabs(a.layers) else os.path.join(root, a.layers), f"{s['id']}.png"))
        Image.alpha_composite(base.convert("RGBA"), lay).convert("RGB").save(
            os.path.join(out, f"{s['id']}.png"))
        n = len(rows) if isinstance(rows, str) else len(rows)
        print(f"  {s['id']:<7} 文案 {n} 字")
if __name__ == "__main__":
    main()
