"""人物档案页（dossier）合成长图：单张 1080×1440，仿古宣纸底、卷轴牌匾小标题。

与原四格册的分工一致：AI 只出插画，所有汉字由 PIL 排版。
版式来源：公众号里流行的「一人一张」人物档案卡，信息密集、一块一块并列，
与四格册的「逐页因果推进」是两种体裁，本脚本只管档案卡。
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1440

# ── 配色（仿古宣纸） ─────────────────────────────────────────
PAPER = (246, 240, 226)
PAPER_DK = (238, 228, 208)
INK = (43, 36, 28)
INK_MID = (78, 66, 52)
INK_LT = (128, 112, 92)
SEAL = (162, 54, 42)
GOLD = (176, 141, 82)
RULE = (196, 178, 148)

# ── 字体 ────────────────────────────────────────────────────
FONT_DIR = Path("/Users/johnnyzhang/Library/Fonts")
SERIF_R = str(FONT_DIR / "SourceHanSerifSC-Regular.otf")
SERIF_M = str(FONT_DIR / "SourceHanSerifSC-Medium.otf")
SERIF_B = str(FONT_DIR / "SourceHanSerifSC-Bold.otf")
SERIF_H = str(FONT_DIR / "SourceHanSerifSC-Heavy.otf")
MINCHO = str(FONT_DIR / "汇文明朝体.ttf")


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


# ── 宣纸底 ───────────────────────────────────────────────────
def make_paper(seed: int = 7) -> Image.Image:
    """纸色底 + 细颗粒 + 四角淡晕，避免大面积死白。"""
    base = Image.new("RGB", (W, H), PAPER)
    px = base.load()
    import random

    rnd = random.Random(seed)
    for y in range(H):
        for x in range(0, W, 1):
            n = rnd.randint(-5, 5)
            r, g, b = px[x, y]
            px[x, y] = (max(0, min(255, r + n)), max(0, min(255, g + n)), max(0, min(255, b + n)))
    # 四角晕染
    vig = Image.new("L", (W, H), 0)
    dv = ImageDraw.Draw(vig)
    for i in range(60):
        a = int(10 * (1 - i / 60))
        dv.rectangle((i * 3, i * 3, W - i * 3, H - i * 3), outline=a, width=3)
    warm = Image.new("RGB", (W, H), (226, 210, 182))
    return Image.composite(warm, base, vig.filter(ImageFilter.GaussianBlur(40)))


def vgrad(img: Image.Image, box, c1, c2) -> None:
    x0, y0, x1, y1 = box
    g = Image.new("RGB", (1, max(1, y1 - y0)))
    dg = ImageDraw.Draw(g)
    for i in range(max(1, y1 - y0)):
        t = i / max(1, y1 - y0 - 1)
        dg.point((0, i), tuple(int(c1[k] + (c2[k] - c1[k]) * t) for k in range(3)))
    img.paste(g.resize((x1 - x0, max(1, y1 - y0))), (x0, y0))


# ── 部件 ────────────────────────────────────────────────────
def plank(canvas: Image.Image, x: int, y: int, w: int, h: int, text: str, size: int = 30) -> None:
    """木质牌匾式小标题。"""
    d = ImageDraw.Draw(canvas)
    d.rectangle((x, y, x + w, y + h), fill=(74, 58, 42))
    vgrad(canvas, (x + 2, y + 2, x + w - 2, y + h - 2), (88, 70, 50), (62, 48, 34))
    d.rectangle((x, y, x + w, y + h), outline=(46, 36, 26), width=2)
    d.rectangle((x + 5, y + 5, x + w - 5, y + h - 5), outline=GOLD, width=1)
    f = font(MINCHO, size)
    d.text((x + 26, y + h / 2 + 1), text, font=f, fill=(240, 231, 210), anchor="lm")
    # 卯钉
    for cx in (x + 12, x + w - 12):
        d.ellipse((cx - 3, y + h / 2 - 3, cx + 3, y + h / 2 + 3), fill=(196, 168, 116))


def seal(canvas: Image.Image, x: int, y: int, size: int = 26) -> None:
    """白文方印：红底挖出两字。"""
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle((x, y, x + size, y + size), radius=3, fill=SEAL)
    d.rounded_rectangle((x + 3, y + 3, x + size - 3, y + size - 3), radius=2, outline=(240, 226, 210), width=1)


def panel(canvas: Image.Image, box, fill=(250, 245, 233), outline=RULE, radius=8, width=1) -> None:
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def wrap(text: str, f: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    lines, cur = [], ""
    for ch in text:
        if ch == "\n":
            lines.append(cur)
            cur = ""
            continue
        if f.getlength(cur + ch) > max_w and cur:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines


def para(canvas: Image.Image, x: int, y: int, text: str, f, max_w: int, fill=INK, lead: int = 1.75) -> int:
    d = ImageDraw.Draw(canvas)
    lh = int(f.size * lead)
    for line in wrap(text, f, max_w):
        d.text((x, y), line, font=f, fill=fill)
        y += lh
    return y


def bubble(canvas: Image.Image, cx: int, cy: int, r: int, n: int, label: str | None = None) -> None:
    """圆框小图位。有图就贴图，无图画淡色圈占位。"""
    d = ImageDraw.Draw(canvas)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(232, 222, 202), outline=RULE, width=2)
    if label:
        d.text((cx, cy), label, font=font(SERIF_R, 15), fill=INK_LT, anchor="mm")


def circle_photo(canvas: Image.Image, path: Path, cx: int, cy: int, r: int) -> bool:
    if not path or not path.exists():
        return False
    im = Image.open(path).convert("RGB")
    s = min(im.size)
    im = im.crop(((im.width - s) // 2, (im.height - s) // 2, (im.width + s) // 2, (im.height + s) // 2))
    im = im.resize((2 * r, 2 * r), Image.LANCZOS)
    mask = Image.new("L", (2 * r, 2 * r), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, 2 * r, 2 * r), fill=255)
    canvas.paste(im, (cx - r, cy - r), mask)
    d = ImageDraw.Draw(canvas)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=RULE, width=2)
    return True


# ── 主版式 ──────────────────────────────────────────────────
def build(data: dict, panels_dir: Path, out: Path) -> Path:
    canvas = make_paper().convert("RGB")
    d = ImageDraw.Draw(canvas)
    M = 48

    # ── 顶部：题名 + 画像 + 引句 ────────────────────────────
    # 画像位（先用占位，后贴图）
    portrait_box = (560, 44, 1000, 372)

    # 大题名（两字，竖排感用横排大字）
    name = data["name"]
    f_name = font(MINCHO, 132)
    d.text((M + 6, 42), name, font=f_name, fill=INK)
    name_w = f_name.getlength(name)

    # 「唐代诗人」竖排小标签
    tag_x = M + 20 + int(name_w) + 26
    tag_y = 66
    f_tag = font(SERIF_M, 19)
    d.rectangle((tag_x, tag_y, tag_x + 30, tag_y + 116), fill=SEAL)
    for i, ch in enumerate(data["style"]):
        d.text((tag_x + 15, tag_y + 18 + i * 27), ch, font=f_tag, fill=(247, 238, 220), anchor="mt")

    # 生卒
    fy = 196
    d.text((M + 10, fy), f"（{data['dates']}）", font=font(SERIF_R, 26), fill=INK_MID)
    d.text((M + 10 + font(SERIF_R, 26).getlength(f"（{data['dates']}）") + 14, fy + 6),
           data["dates_note"], font=font(SERIF_R, 15), fill=INK_LT)

    # 简介
    intro_y = 244
    d.rectangle((M + 8, intro_y, M + 12, intro_y + 86), fill=GOLD)
    INTRO_MAX_W = 452
    para(canvas, M + 26, intro_y - 2, data["intro"], font(SERIF_R, 20), INTRO_MAX_W, lead=1.6)

    # 引句（右上，竖排）
    qx = 1010
    f_q = font(MINCHO, 25)
    qtext = data["quote"]["text"]
    # 竖排：每行 6 字，右起
    per = 6
    cols = [qtext[i:i + per] for i in range(0, len(qtext), per)]
    for ci, col in enumerate(cols):
        for i, ch in enumerate(col):
            d.text((qx - ci * 34, 78 + i * 30), ch, font=f_q, fill=INK_MID)
    d.text((qx - (len(cols) - 1) * 34 - 4, 78 + per * 30 + 6),
           data["quote"]["from"], font=font(SERIF_R, 15), fill=INK_LT, anchor="ra")
    seal(canvas, qx - (len(cols) - 1) * 34 - 4, 78 + per * 30 + 30, 22)

    # 画像（若无图，画淡色框占位）
    pb = portrait_box
    panel(canvas, pb, fill=(240, 232, 216), outline=None, radius=6)
    if not circle_photo(canvas, panels_dir / "portrait.png", (pb[0] + pb[2]) // 2, (pb[1] + pb[3]) // 2, 0):
        pass
    ppath = panels_dir / "portrait.png"
    if ppath.exists():
        im = Image.open(ppath).convert("RGB")
        im = im.resize((pb[2] - pb[0], pb[3] - pb[1]), Image.LANCZOS)
        mask = Image.new("L", im.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, im.width, im.height), radius=6, fill=255)
        # 边缘羽化，让画像融进纸底
        mask = mask.filter(ImageFilter.GaussianBlur(6))
        canvas.paste(im, (pb[0], pb[1]), mask)
    else:
        d.text(((pb[0] + pb[2]) // 2, (pb[1] + pb[3]) // 2), "画像待出",
               font=font(SERIF_R, 22), fill=(178, 164, 140), anchor="mm")

    # ── 生平时间轴 ──────────────────────────────────────────
    y0 = 386
    plank(canvas, M, y0, 168, 46, "生 平")
    tl_y = y0 + 132
    n = len(data["timeline"])
    track_x0, track_x1 = M + 60, W - M - 60
    d.line((track_x0, tl_y, track_x1, tl_y), fill=(150, 130, 104), width=3)
    step = (track_x1 - track_x0) / max(1, n - 1)
    r = 32
    for i, node in enumerate(data["timeline"]):
        cx = int(track_x0 + i * step)
        d.polygon([(cx, tl_y - 3), (cx - 7, tl_y - 12), (cx + 7, tl_y - 12)], fill=(150, 130, 104)) if i else None
        circle_photo(canvas, panels_dir / f"t{i + 1}.png", cx, tl_y, r) or bubble(canvas, cx, tl_y, r, i + 1)
        f_t = font(SERIF_B, 16)
        d.text((cx, tl_y + r + 16), node["title"], font=f_t, fill=INK, anchor="mt")
        para(canvas, cx - 82, tl_y + r + 42, node["text"], font(SERIF_R, 12), 164, INK_MID, lead=1.45)
    # 时间轴右侧箭头
    d.polygon([(track_x1 + 14, tl_y), (track_x1 + 2, tl_y - 8), (track_x1 + 2, tl_y + 8)], fill=(150, 130, 104))

    # ── 代表作（五帧） ───────────────────────────────────────
    y1 = 686
    plank(canvas, M, y1, 196, 46, "代表作品")
    fw, fh = 150, 232
    fgap = 14
    for i, wk in enumerate(data["works"]):
        fx = M + i * (fw + fgap)
        fy0 = y1 + 66
        panel(canvas, (fx, fy0, fx + fw, fy0 + fh + 34), fill=(252, 248, 238))
        img_path = panels_dir / f"w{i + 1}.png"
        if img_path.exists():
            im = Image.open(img_path).convert("RGB")
            im = im.resize((fw - 8, fh - 8), Image.LANCZOS)
            canvas.paste(im, (fx + 4, fy0 + 4))
        else:
            d.rounded_rectangle((fx + 4, fy0 + 4, fx + fw - 4, fy0 + fh - 4), radius=3,
                                fill=(236, 228, 210), outline=(214, 202, 178))
        d.text((fx + fw / 2, fy0 + fh + 17), f"《{wk['title']}》", font=font(SERIF_R, 12),
               fill=INK, anchor="mm")

    # ── 诗风特点（右栏） ────────────────────────────────────
    px = M + 5 * (fw + fgap) + 18
    pw = W - M - px
    plank(canvas, px, y1, 202, 46, "诗风特点")
    fyt = y1 + 66
    for i, ft in enumerate(data["features"]):
        ey = fyt + i * 64
        d.ellipse((px + 2, ey + 2, px + 14, ey + 14), outline=SEAL, width=2)
        d.text((px + 8, ey + 8), str(i + 1), font=font(SERIF_R, 9), fill=SEAL, anchor="mm")
        d.text((px + 22, ey - 1), ft["t"], font=font(SERIF_M, 16), fill=INK)
        para(canvas, px + 24, ey + 25, ft["d"], font(SERIF_R, 12), pw - 26, INK_MID, lead=1.45)

    # ── 主要成就与地位 ──────────────────────────────────────
    y2 = 1042
    plank(canvas, M, y2, 264, 46, "成就与地位")
    vgap = 16
    verdict_w = 214
    aw = (W - 2 * M - 3 * vgap - verdict_w - vgap) / 4
    for i, ac in enumerate(data["achievements"]):
        ax = int(M + i * (aw + vgap))
        panel(canvas, (ax, y2 + 62, ax + int(aw), y2 + 214), fill=(252, 248, 238))
        cx = ax + int(aw) // 2
        circle_photo(canvas, panels_dir / f"a{i + 1}.png", cx, y2 + 106, 28) or bubble(canvas, cx, y2 + 106, 28, i + 1)
        d.text((cx, y2 + 148), ac["t"], font=font(SERIF_B, 17), fill=INK, anchor="mt")
        para(canvas, ax + 12, y2 + 176, ac["d"], font(SERIF_R, 12), int(aw) - 24, fill=INK_MID, lead=1.45)

    # ── 右下评价语框 ────────────────────────────────────────
    vx = int(M + 4 * aw + 3 * vgap + vgap)
    vw = W - M - vx
    panel(canvas, (vx, y2 + 62, vx + vw, y2 + 214), fill=(248, 242, 228), outline=GOLD, width=2)
    para(canvas, vx + 16, y2 + 80, data["verdict"], font(SERIF_R, 14), vw - 32, INK_MID, lead=1.6)

    # ── 页脚 ────────────────────────────────────────────────
    d.line((M, H - 62, W - M, H - 62), fill=RULE, width=1)
    para(canvas, M, H - 52, data["footnote"], font(SERIF_R, 12), W - 2 * M - 120, INK_LT, lead=1.5)
    d.text((W - M, H - 40), "学古诗 · 诗人档案", font=font(SERIF_R, 12), fill=INK_LT, anchor="rm")

    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out)
    print("写出", out, canvas.size)
    return out


if __name__ == "__main__":
    spec = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("build/li-qiao/dossier.json")
    data = json.loads(spec.read_text())
    build(data, spec.parent / "panels", spec.parent / ("%s_dossier.png" % data["name"]))
