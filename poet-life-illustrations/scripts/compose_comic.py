"""四格科普长图合成：格内文字由 PIL 渲染，插画只提供场景。

版面与 1080×1440 竖版一致：页眉（栏目胶囊 + 书名 + 副题）→ 页标题 → 2×2 四格。
每格 = 序号圆标 + 小标题 + 2~4 行正文 + 下方横向插画。
`layout: works` 的页走另一套版式：顶部四帧横带 + 下方 2~4 列代表作清单。

插画缺失时自动画「插画待出」灰块，可先看版式后出图。

用法：
    python -m scripts.compose_comic build/du-fu/comic/pages.yaml --check
    python -m scripts.compose_comic build/du-fu/comic/pages.yaml --pages p1
    python -m scripts.compose_comic build/du-fu/comic/pages.yaml --cover
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from scripts.lib import load_timeline

CANVAS = (1080, 1440)
PAPER = (251, 247, 239)
NAVY = (30, 58, 107)
INK = (48, 44, 38)
MUTED = (122, 106, 82)
LINE = (226, 216, 198)
CARD = (255, 255, 255)
CARD_EDGE = (231, 223, 206)
BADGES = [(196, 106, 58), (74, 122, 88), (58, 108, 150), (150, 96, 132)]

PAD = 44
GAP = 22

FONT_TITLE = ("/System/Library/Fonts/Hiragino Sans GB.ttc", 2)
FONT_HEAD = ("/System/Library/Fonts/Hiragino Sans GB.ttc", 2)
FONT_BODY = ("/System/Library/Fonts/Supplemental/Songti.ttc", 6)
FONT_SMALL = ("/System/Library/Fonts/Hiragino Sans GB.ttc", 0)

# 页眉占高
HEADER_H = 190
TITLE_Y = 236
DIVIDER_Y = 288
GRID_TOP = 308

# 页眉题头排版：字号与留白（像素），按墨迹边界定位，换书名不会跑位
HEAD_PILL_TOP = 18
HEAD_PILL_H = 46
HEAD_TITLE_SIZE = 66
HEAD_GAP1 = 32  # 栏目胶囊底 → 书名墨迹顶
HEAD_GAP2 = 18  # 书名墨迹底 → 副题墨迹顶
HEAD_SUB_SIZE = 22

CELL_W = (CANVAS[0] - 2 * PAD - GAP) // 2
CELL_H = (CANVAS[1] - GRID_TOP - PAD - GAP) // 2
ILLO_RATIO = 0.56  # 插画占卡片高度的比例，其余留给文字
TRIM_RIGHT = 0.070  # 出图右下角平台水印，合成前裁掉
TRIM_BOTTOM = 0.090

# 封面题头排版：字号与两处留白（像素），改这几个数即可调松紧
COVER_TITLE_SIZE = 126
COVER_GAP1 = 62  # 栏目胶囊底 → 标题墨迹顶
COVER_GAP2 = 56  # 标题墨迹底 → 副题框顶

# 「代表作」版式（layout: works）：顶部四帧横带 + 三列作品清单
WORKS_TOP = 306
FRIEZE_H = 196
FRIEZE_GAP = 8
FRAME_RADIUS = 14
CAPTION_GAP = 20  # 横带底 → 小注墨迹中心
COL_RULE_GAP = 46  # 横带底 → 分栏横线
COL_LABEL_GAP = 18  # 分栏横线 → 栏标墨迹顶
ENTRY_GAP = 44  # 栏标顶 → 首条作品顶
WORKS_GAP = 34  # 作品清单的栏间距，比四格版宽，避免体裁小注贴到隔壁栏
WORK_SIZE = 22
WORK_NOTE_SIZE = 17
QUOTE_SIZE = 19  # 16 字（含句号）宽 304px，正好落进 308px 栏宽
QUOTE_LEADING = 25

# 「少而完整」清单页（page.dense）：横带更高、诗句放大，条目铺开到接近页底。
# 不加收束说明段时由内容本身占住版面；`closing` 只作为可选备用。
# 旧册不带 dense 字段，版式完全不变。
DENSE_FRIEZE_H = 250
DENSE_WORK_SIZE = 26
DENSE_QUOTE_SIZE = 25
DENSE_QUOTE_LEADING = 36
DENSE_ROW_H = 140          # 有收束段时的紧凑行高
DENSE_ROW_H_FILL = 200     # 无收束段时的行高上限
CLOSING_TOP_GAP = 26
CLOSING_BOTTOM_GAP = 34
CLOSING_TITLE_SIZE = 23
CLOSING_TEXT_SIZE = 21
CLOSING_LEADING = 34

NO_LINE_START = "，。、；：？！）》」』”’%,.;:?!)"
CLOSING_TOKEN = re.compile(r"《[^》]*》|[A-Za-z0-9._%-]+|[\s\S]", re.S)


def _font(spec: tuple[str, int], size: int) -> ImageFont.FreeTypeFont:
    path, index = spec
    return ImageFont.truetype(path, size, index=index)


def wrap(text: str, font: ImageFont.FreeTypeFont, width: int) -> list[str]:
    lines: list[str] = []
    current = ""
    for ch in text:
        if ch == "\n":
            lines.append(current)
            current = ""
            continue
        trial = current + ch
        if font.getlength(trial) > width and current:
            if ch in NO_LINE_START:  # 避头：标点不另起一行
                lines.append(trial)
                current = ""
                continue
            lines.append(current)
            current = ch
        else:
            current = trial
    if current:
        lines.append(current)
    return lines


def wrap_closing(text: str, font: ImageFont.FreeTypeFont, width: int) -> list[str]:
    """收束文字按字断行，但书名号里的篇名与英文词不从中拆开。"""
    lines: list[str] = []
    current = ""
    for tok in CLOSING_TOKEN.findall(text):
        if tok == "\n":
            lines.append(current)
            current = ""
            continue
        trial = current + tok
        if font.getlength(trial) > width and current:
            if tok in NO_LINE_START:
                lines.append(trial)
                current = ""
                continue
            lines.append(current)
            current = tok
        else:
            current = trial
    if current:
        lines.append(current)
    return lines


def _rounded_mask(size: tuple[int, int], radius: int, corners=(True, True, True, True)) -> Image.Image:
    mask = Image.new("L", size, 0)
    d = ImageDraw.Draw(mask)
    d.rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), radius=radius, fill=255)
    if not all(corners):
        tl, tr, br, bl = corners
        if not tl:
            d.rectangle((0, 0, radius, radius), fill=0)
        if not tr:
            d.rectangle((size[0] - radius - 1, 0, size[0] - 1, radius), fill=0)
        if not br:
            d.rectangle((size[0] - radius - 1, size[1] - radius - 1, size[0] - 1, size[1] - 1), fill=0)
        if not bl:
            d.rectangle((0, size[1] - radius - 1, radius, size[1] - 1), fill=0)
    return mask


def _paste_rounded(base: Image.Image, img: Image.Image, box: tuple[int, int, int, int], radius: int, corners) -> None:
    w, h = box[2] - box[0], box[3] - box[1]
    layer = img.resize((w, h), Image.LANCZOS).convert("RGBA")
    layer.putalpha(_rounded_mask((w, h), radius, corners))
    base.alpha_composite(layer, (box[0], box[1]))


def _trim_watermark(img: Image.Image) -> Image.Image:
    """出图右下角带平台水印，先裁掉再排版。"""
    w, h = img.size
    return img.crop((0, 0, int(w * (1 - TRIM_RIGHT)), int(h * (1 - TRIM_BOTTOM))))


def _cover_crop(img: Image.Image, size: tuple[int, int]) -> Image.Image:
    tw, th = size
    scale = max(tw / img.width, th / img.height)
    resized = img.resize((max(1, round(img.width * scale)), max(1, round(img.height * scale))), Image.LANCZOS)
    left = (resized.width - tw) // 2
    top = (resized.height - th) // 2
    return resized.crop((left, top, left + tw, top + th))


def _top_fade(height: int, width: int, px: int = 90) -> Image.Image:
    """插画顶部压一层纸色渐变，让画面与白卡过渡自然。"""
    grad = Image.new("L", (1, px), 0)
    for y in range(px):
        grad.putpixel((0, y), int(255 * (1 - y / px) ** 1.4))
    grad = grad.resize((width, px))
    layer = Image.new("RGBA", (width, px), PAPER + (0,))
    layer.putalpha(grad)
    return layer


def _draw_pill(draw: ImageDraw.ImageDraw, center_x: int, top: int, text: str, font, fill, color=(255, 255, 255)) -> None:
    tw = font.getlength(text)
    h = 46
    w = tw + 44
    box = (center_x - w / 2, top, center_x + w / 2, top + h)
    draw.rounded_rectangle(box, radius=h / 2, fill=fill)
    draw.text((center_x, top + h / 2), text, font=font, fill=color, anchor="mm")


def draw_header(canvas: Image.Image, meta: dict) -> None:
    draw = ImageDraw.Draw(canvas)
    _draw_pill(draw, CANVAS[0] // 2, HEAD_PILL_TOP, meta.get("work", "漫画科普图解"), _font(FONT_SMALL, 24), (60, 94, 147))

    name_font = _font(FONT_TITLE, HEAD_TITLE_SIZE)
    nbox = name_font.getbbox(meta["name"], anchor="mm")
    name_cy = HEAD_PILL_TOP + HEAD_PILL_H + HEAD_GAP1 - nbox[1]
    draw.text((CANVAS[0] // 2, name_cy), meta["name"], font=name_font, fill=NAVY, anchor="mm")

    sub = meta.get("subtitle")
    if sub:
        sub_font = _font(FONT_BODY, HEAD_SUB_SIZE)
        sbox = sub_font.getbbox(sub, anchor="mm")
        sub_cy = name_cy + nbox[3] + HEAD_GAP2 - sbox[1]
        draw.text((CANVAS[0] // 2, sub_cy), sub, font=sub_font, fill=MUTED, anchor="mm")


def draw_page_title(
    canvas: Image.Image,
    title: str,
    index: int,
    total: int,
    kicker: str | None = None,
    person: str | None = None,
) -> None:
    draw = ImageDraw.Draw(canvas)
    font = _font(FONT_HEAD, 40)
    draw.line((PAD + 8, TITLE_Y - 24, PAD + 8, TITLE_Y + 24), fill=BADGES[0], width=8)
    draw.text((PAD + 30, TITLE_Y), title, font=font, fill=NAVY, anchor="lm")

    small = _font(FONT_SMALL, 22)
    num = f"{index:02d} / {total:02d}"
    num_w = small.getlength(num)
    draw.text((CANVAS[0] - PAD, TITLE_Y + 2), num, font=small, fill=(160, 148, 128), anchor="rm")
    kright = CANVAS[0] - PAD - num_w - 20
    kw = 0.0
    if kicker:  # 章节标签，右对齐接在页码左边
        draw.text((kright, TITLE_Y + 2), kicker, font=small, fill=MUTED, anchor="rm")
        draw.line((kright + 9, TITLE_Y - 9, kright + 9, TITLE_Y + 11), fill=LINE, width=2)
        kw = small.getlength(kicker)

    if person:  # 一人一页的合册：姓名胶囊放在章节标签左侧，比小字更醒目
        pfont = _font(FONT_HEAD, 26)
        pw = pfont.getlength(person) + 30
        ph = 42
        pright = kright - kw - 16
        pleft = pright - pw
        draw.rounded_rectangle(
            (pleft, TITLE_Y - ph // 2, pright, TITLE_Y + ph // 2),
            radius=10,
            fill=NAVY,
        )
        draw.text(((pleft + pright) // 2, TITLE_Y), person, font=pfont, fill=(255, 255, 255), anchor="mm")

    x0 = PAD
    while x0 < CANVAS[0] - PAD:
        draw.line((x0, DIVIDER_Y, min(CANVAS[0] - PAD, x0 + 6), DIVIDER_Y), fill=LINE, width=2)
        x0 += 12


def draw_panel(canvas: Image.Image, panel: dict, x: int, y: int, badge: tuple[int, int, int], illo_path: Path | None) -> None:
    draw = ImageDraw.Draw(canvas)
    card = (x, y, x + CELL_W, y + CELL_H)
    draw.rounded_rectangle(card, radius=26, fill=CARD, outline=CARD_EDGE, width=2)

    # 序号圆标
    d = 52
    cx, cy = x + 22, y + 22
    draw.ellipse((cx, cy, cx + d, cy + d), fill=badge)
    draw.text((cx + d / 2, cy + d / 2 + 1), str(panel["no"]), font=_font(FONT_SMALL, 30), fill=(255, 255, 255), anchor="mm")

    draw.text((cx + d + 14, cy + d / 2 + 1), panel["head"], font=_font(FONT_HEAD, 30), fill=NAVY, anchor="lm")

    body_font = _font(FONT_BODY, 24)
    body_w = CELL_W - 52
    lines = wrap(panel["text"], body_font, body_w)
    ty = cy + d + 22
    for line in lines:
        draw.text((x + 26, ty), line, font=body_font, fill=INK)
        ty += 38

    illo_h = int(CELL_H * ILLO_RATIO)
    illo_top = y + CELL_H - illo_h
    box = (x, illo_top, x + CELL_W, y + CELL_H)
    if illo_path and illo_path.exists():
        with Image.open(illo_path) as opened:
            img = _cover_crop(_trim_watermark(opened.convert("RGB")), (CELL_W, illo_h))
        _paste_rounded(canvas, img, box, 26, (False, False, True, True))
        canvas_rgba = canvas
        canvas_rgba.alpha_composite(_top_fade(illo_h, CELL_W), (x, illo_top))
    else:
        draw.rounded_rectangle(box, radius=26, fill=(238, 233, 222))
        draw.text(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), "插画待出", font=_font(FONT_SMALL, 24), fill=(180, 170, 152), anchor="mm")


def _column_widths(count: int) -> tuple[int, int]:
    usable = CANVAS[0] - 2 * PAD
    w = (usable - WORKS_GAP * (count - 1)) // count
    return w, usable


def draw_frieze(canvas: Image.Image, frames: list[dict], panels_dir: Path, frieze_h: int = FRIEZE_H) -> None:
    """顶部横带：几帧插画等宽并置，各配一行小注，交代「一生四个断面」。"""
    draw = ImageDraw.Draw(canvas)
    n = len(frames)
    if not n:
        return
    w = (CANVAS[0] - 2 * PAD - FRIEZE_GAP * (n - 1)) // n
    x = PAD
    cap_font = _font(FONT_SMALL, 18)
    for frame in frames:
        box = (x, WORKS_TOP, x + w, WORKS_TOP + frieze_h)
        path = panels_dir / frame["image"]
        if path.exists():
            with Image.open(path) as opened:
                img = _cover_crop(_trim_watermark(opened.convert("RGB")), (w, frieze_h))
            _paste_rounded(canvas, img, box, FRAME_RADIUS, (True, True, True, True))
        else:
            draw.rounded_rectangle(box, radius=FRAME_RADIUS, fill=(238, 233, 222))
            draw.text(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), "待出", font=_font(FONT_SMALL, 20), fill=(180, 170, 152), anchor="mm")
        if frame.get("caption"):
            draw.text((x + w / 2, WORKS_TOP + frieze_h + CAPTION_GAP), frame["caption"], font=cap_font, fill=MUTED, anchor="mm")
        x += w + FRIEZE_GAP


def quote_line(item: dict) -> str:
    """清单页的名句统一以「。」收尾：引用成句要断，数据漏写也补齐。"""
    text = (item.get("line") or "").strip()
    if not text:
        return text
    return text.rstrip("。.．") + "。"


def draw_closing(canvas: Image.Image, closing: dict, top: int, bottom: int) -> None:
    """清单下方的一块收束文字：条目少下来之后，用它接住下半页的空白。"""
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle((PAD, top, CANVAS[0] - PAD, bottom), radius=20, fill=(246, 241, 231), outline=CARD_EDGE, width=2)
    draw.rounded_rectangle((PAD + 22, top + 20, PAD + 28, bottom - 20), radius=3, fill=BADGES[0])
    x = PAD + 48
    label = closing.get("label") or "读这一页"
    font = _font(FONT_BODY, CLOSING_TEXT_SIZE)
    lines = wrap_closing(closing.get("text", ""), font, CANVAS[0] - 2 * PAD - 96)
    content_h = CLOSING_TITLE_SIZE + 18 + len(lines) * CLOSING_LEADING
    y = top + max(22, (bottom - top - content_h) // 2)
    draw.text((x, y), label, font=_font(FONT_HEAD, CLOSING_TITLE_SIZE), fill=NAVY, anchor="lt")
    y += CLOSING_TITLE_SIZE + 18
    for line in lines:
        draw.text((x, y), line, font=font, fill=INK, anchor="lt")
        y += CLOSING_LEADING


def works_geometry(page: dict) -> dict:
    """排版与 --check 共用的几何参数，避免两处算出来的行高不一致。"""
    dense = bool(page.get("dense"))
    columns = page.get("columns") or []
    rows = max((len(c["items"]) for c in columns), default=0)
    frieze_h = int(page.get("frieze_h", DENSE_FRIEZE_H if dense else FRIEZE_H))
    entry_top = WORKS_TOP + frieze_h + COL_RULE_GAP + COL_LABEL_GAP + ENTRY_GAP
    if dense:
        if page.get("closing"):
            default_row = DENSE_ROW_H
        else:
            default_row = min(DENSE_ROW_H_FILL, int((CANVAS[1] - PAD - entry_top) / max(1, rows)))
        row_h = int(page.get("row_height", default_row))
    else:
        row_h = int((CANVAS[1] - PAD - entry_top) / max(1, rows))
    return {
        "dense": dense,
        "rows": rows,
        "frieze_h": frieze_h,
        "entry_top": entry_top,
        "row_h": row_h,
        "list_bottom": entry_top + rows * row_h,
        "work_size": int(page.get("work_size", DENSE_WORK_SIZE if dense else WORK_SIZE)),
        "quote_size": int(page.get("quote_size", DENSE_QUOTE_SIZE if dense else QUOTE_SIZE)),
        "leading": int(page.get("quote_leading", DENSE_QUOTE_LEADING if dense else QUOTE_LEADING)),
    }


def draw_works(canvas: Image.Image, page: dict, panels_dir: Path) -> None:
    """代表作清单：栏标 + 一组「篇名 / 诗句」条目；dense 页行高固定、下方接收束文字。"""
    draw = ImageDraw.Draw(canvas)
    geo = works_geometry(page)
    draw_frieze(canvas, page.get("frames") or [], panels_dir, geo["frieze_h"])

    columns = page.get("columns") or []
    if not columns:
        return
    col_w, _ = _column_widths(len(columns))
    rule_y = WORKS_TOP + geo["frieze_h"] + COL_RULE_GAP
    draw.line((PAD, rule_y, CANVAS[0] - PAD, rule_y), fill=LINE, width=1)
    label_top = rule_y + COL_LABEL_GAP
    entry_top = geo["entry_top"]
    row_h = geo["row_h"]

    label_font = _font(FONT_HEAD, 25)
    note_font = _font(FONT_SMALL, WORK_NOTE_SIZE)
    work_font = _font(FONT_HEAD, geo["work_size"])
    quote_font = _font(FONT_BODY, geo["quote_size"])

    for ci, col in enumerate(columns):
        x = PAD + ci * (col_w + WORKS_GAP)
        draw.rectangle((x, label_top + 3, x + 6, label_top + 29), fill=BADGES[ci % len(BADGES)])
        draw.text((x + 16, label_top), col["label"], font=label_font, fill=NAVY, anchor="lt")
        if col.get("note"):
            draw.text((x + col_w, label_top + 8), col["note"], font=note_font, fill=(160, 148, 128), anchor="rt")

        for ri, item in enumerate(col["items"]):
            y = entry_top + ri * row_h
            draw.text((x, y), item["work"], font=work_font, fill=NAVY, anchor="lt")
            if item.get("note"):
                draw.text((x + col_w, y + 4), item["note"], font=note_font, fill=(178, 166, 148), anchor="rt")
            ty = y + geo["work_size"] + 8
            for line in wrap(quote_line(item), quote_font, col_w)[:2]:
                draw.text((x, ty), line, font=quote_font, fill=INK, anchor="lt")
                ty += geo["leading"]
            draw.line((x, y + row_h - 12, x + col_w, y + row_h - 12), fill=LINE, width=1)

    if geo["dense"] and page.get("closing"):
        draw_closing(
            canvas,
            page["closing"],
            geo["list_bottom"] + CLOSING_TOP_GAP,
            CANVAS[1] - PAD - CLOSING_BOTTOM_GAP,
        )

    if page.get("footnote"):
        draw.text(
            (CANVAS[0] - PAD, CANVAS[1] - 22),
            page["footnote"],
            font=_font(FONT_SMALL, 16),
            fill=(168, 158, 142),
            anchor="rm",
        )


def compose_page(page: dict, index: int, total: int, meta: dict, panels_dir: Path, out: Path) -> Path:
    canvas = Image.new("RGBA", CANVAS, PAPER + (255,))
    draw_header(canvas, meta)
    draw_page_title(canvas, page["title"], index, total, page.get("kicker"), page.get("person"))

    if page.get("layout") == "works":
        draw_works(canvas, page, panels_dir)
    else:
        for i, panel in enumerate(page["panels"]):
            col, row = i % 2, i // 2
            x = PAD + col * (CELL_W + GAP)
            y = GRID_TOP + row * (CELL_H + GAP)
            panel = dict(panel, no=i + 1)
            illo = panels_dir / f"{page['id']}_{i + 1}.png"
            draw_panel(canvas, panel, x, y, BADGES[i % len(BADGES)], illo)

    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out, quality=95)
    return out


def _gradient_block(size: tuple[int, int], top_alpha: int, bottom_alpha: int, color=PAPER) -> Image.Image:
    w, h = size
    grad = Image.new("L", (1, h))
    for y in range(h):
        t = y / max(1, h - 1)
        grad.putpixel((0, y), int(top_alpha + (bottom_alpha - top_alpha) * t))
    grad = grad.resize((w, h))
    layer = Image.new("RGBA", (w, h), color + (0,))
    layer.putalpha(grad)
    return layer


def compose_cover(page: dict, meta: dict, illo: Path | None, out: Path) -> Path:
    canvas = Image.new("RGBA", CANVAS, PAPER + (255,))
    if illo and illo.exists():
        with Image.open(illo) as opened:
            canvas = _cover_crop(opened.convert("RGB"), CANVAS).convert("RGBA")
    # 顶部纸色渐变承载标题，底部略压暗放标签
    canvas.alpha_composite(_gradient_block((CANVAS[0], 560), 246, 0), (0, 0))
    canvas.alpha_composite(_gradient_block((CANVAS[0], 300), 0, 220), (0, CANVAS[1] - 300))

    draw = ImageDraw.Draw(canvas)
    # 三段纵向节奏：胶囊底 → GAP1 → 标题墨迹顶 → 标题墨迹底 → GAP2 → 副题框顶
    # 按墨迹边界定位而非字体行高，不同书名照样对齐
    pill_top, pill_h = 34, 46
    _draw_pill(draw, CANVAS[0] // 2, pill_top, meta.get("work", "漫画科普图解"), _font(FONT_SMALL, 28), (60, 94, 147))

    title_font = _font(FONT_TITLE, COVER_TITLE_SIZE)
    tbox = title_font.getbbox(meta["name"], anchor="mm")
    title_cy = pill_top + pill_h + COVER_GAP1 - tbox[1]
    draw.text((CANVAS[0] // 2, title_cy), meta["name"], font=title_font, fill=NAVY, anchor="mm")

    if meta.get("subtitle"):
        sub_font = _font(FONT_BODY, 32)
        tw = sub_font.getlength(meta["subtitle"])
        sub_y = title_cy + tbox[3] + COVER_GAP2 + 26
        draw.rounded_rectangle(
            (CANVAS[0] / 2 - tw / 2 - 26, sub_y - 26, CANVAS[0] / 2 + tw / 2 + 26, sub_y + 26),
            radius=26,
            fill=(255, 255, 255, 235),
            outline=LINE,
            width=2,
        )
        draw.text((CANVAS[0] / 2, sub_y), meta["subtitle"], font=sub_font, fill=MUTED, anchor="mm")

    tags = page.get("tags") or []
    if tags:
        font = _font(FONT_SMALL, 26)
        widths = [font.getlength(t) + 40 for t in tags]
        total_w = sum(widths) + 14 * (len(tags) - 1)
        x = (CANVAS[0] - total_w) / 2
        y = CANVAS[1] - 118
        for tag, tw in zip(tags, widths):
            draw.rounded_rectangle((x, y, x + tw, y + 52), radius=26, fill=(255, 255, 255, 235), outline=LINE, width=2)
            draw.text((x + tw / 2, y + 27), tag, font=font, fill=NAVY, anchor="mm")
            x += tw + 14

    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out, quality=95)
    return out


def check_spec(data: dict) -> int:
    """排字前先查文案：正文超 3 行会压到插画，标题过长会撞页码与章节标签。"""
    body_font = _font(FONT_BODY, 24)
    head_font = _font(FONT_HEAD, 40)
    small = _font(FONT_SMALL, 22)
    body_w = CELL_W - 52
    problems = 0
    total = 0
    for page in data["pages"]:
        num_w = small.getlength("00 / 00")
        limit = CANVAS[0] - PAD - num_w - 20
        if page.get("kicker"):
            limit -= small.getlength(page["kicker"]) + 16
        if page.get("person"):
            pfont = _font(FONT_HEAD, 26)
            limit -= pfont.getlength(page["person"]) + 30 + 16
        room = limit - (PAD + 30)
        tw = head_font.getlength(page["title"])
        mark = ""
        if tw > room:
            mark += f"  ✗ 标题超宽 {int(tw)}＞{int(room)}"
            problems += 1

        if page.get("layout") == "works":
            columns = page.get("columns") or []
            frames = page.get("frames") or []
            if not 2 <= len(frames) <= 5:
                mark += f"  ✗ 插图 {len(frames)} 帧（应为 2~5）"
                problems += 1
            if not 2 <= len(columns) <= 4:
                mark += f"  ✗ 分栏 {len(columns)}（应为 2~4）"
                problems += 1
            print(f"[{page['id']}] {page['title']}  {int(tw)}px  · 作品清单{mark}")
            col_w, _ = _column_widths(len(columns))
            geo = works_geometry(page)
            quote_font = _font(FONT_BODY, geo["quote_size"])
            work_font = _font(FONT_HEAD, geo["work_size"])
            rows = geo["rows"]
            for col in columns:
                print(f"    栏 {col['label']}  {len(col['items'])} 首")
                for item in col["items"]:
                    flag = ""
                    if not item.get("line"):
                        flag += "  ✗ 缺名句"
                        problems += 1
                    lines = wrap(quote_line(item), quote_font, col_w)
                    if len(lines) > 2:
                        flag += f"  ✗ 名句 {len(lines)} 行（上限 2）"
                        problems += 1
                    if work_font.getlength(item["work"]) > col_w - 46:
                        flag += "  ✗ 篇名超宽"
                        problems += 1
                    print(f"      {item['work']}  {len(quote_line(item))} 字 {len(lines)} 行{flag}")
                    total += 1
            print(f"      · 行高 {geo['row_h']}px，最多 {rows} 行")
            if geo["dense"]:
                closing = page.get("closing") or {}
                if not closing.get("text"):
                    print(f"      · 无收束段，清单铺到 {geo['list_bottom']}px，页底留 {CANVAS[1] - PAD - geo['list_bottom']}px")
                else:
                    card_top = geo["list_bottom"] + CLOSING_TOP_GAP
                    card_bottom = CANVAS[1] - PAD - CLOSING_BOTTOM_GAP
                    cfont = _font(FONT_BODY, CLOSING_TEXT_SIZE)
                    clines = wrap_closing(closing.get("text", ""), cfont, CANVAS[0] - 2 * PAD - 96)
                    cap = max(0, (card_bottom - card_top - 44 - CLOSING_TITLE_SIZE - 18) // CLOSING_LEADING)
                    flag = ""
                    if len(clines) > cap:
                        flag += f"  ✗ 收束文字 {len(clines)} 行（上限 {cap}）"
                        problems += 1
                    if card_bottom <= card_top + 90:
                        flag += "  ✗ 收束区高度不足"
                        problems += 1
                    print(f"      · 收束区 {card_top}–{card_bottom}px，{len(clines)} / {cap} 行{flag}")
            continue

        panels = page.get("panels", [])
        if len(panels) != 4:
            mark += f"  ✗ 格数 {len(panels)}≠4"
            problems += 1
        print(f"[{page['id']}] {page['title']}  {int(tw)}px{mark}")
        for i, panel in enumerate(panels, 1):
            lines = wrap(panel["text"], body_font, body_w)
            flag = ""
            if len(lines) > 3:
                flag += f"  ✗ 正文 {len(lines)} 行（上限 3）"
                problems += 1
            elif len(lines) == 3:
                flag += "  · 3 行（贴边）"
            if not panel.get("scene"):
                flag += "  ✗ 缺 scene"
                problems += 1
            if len(panel.get("head", "")) > 6:
                flag += "  · 小标题超 6 字"
            print(f"    {i} {panel.get('head', '?')}  {len(panel['text'])} 字 {len(lines)} 行{flag}")
            total += 1
    print(f"\n{len(data['pages'])} 页 / {total} 格，问题 {problems} 处")
    return 1 if problems else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="合成四格科普长图")
    parser.add_argument("spec", help="pages.yaml")
    parser.add_argument("--out", default=None, help="输出目录（默认与 spec 同目录）")
    parser.add_argument("--pages", default=None, help="只出指定页，逗号分隔")
    parser.add_argument("--panels", default=None, help="插画目录（默认 <out>/panels）")
    parser.add_argument("--cover", action="store_true", help="只出封面")
    parser.add_argument("--check", action="store_true", help="只查文案长度，不出图")
    args = parser.parse_args(argv)

    spec_path = Path(args.spec)
    data = load_timeline(spec_path)
    out_dir = Path(args.out) if args.out else spec_path.parent
    panels_dir = Path(args.panels) if args.panels else out_dir / "panels"
    meta = data.get("meta", {})

    if args.check:
        return check_spec(data)

    if args.cover:
        page = data.get("cover", {})
        path = compose_cover(page, meta, panels_dir / "cover.png", out_dir / "00_cover.png")
        print(f"cover: {path}")
        return 0

    want = set(args.pages.split(",")) if args.pages else None
    pages = [p for p in data["pages"] if not want or p["id"] in want]
    total = len(data["pages"])
    for page in pages:
        index = [p["id"] for p in data["pages"]].index(page["id"]) + 1
        path = compose_page(page, index, total, meta, panels_dir, out_dir / f"{index:02d}_{page['id']}.png")
        if page.get("layout") == "works":
            missing = sum(1 for f in page.get("frames") or [] if not (panels_dir / f["image"]).exists())
        else:
            missing = sum(1 for i in range(1, 5) if not (panels_dir / f"{page['id']}_{i}.png").exists())
        print(f"{path}  插画缺 {missing}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
