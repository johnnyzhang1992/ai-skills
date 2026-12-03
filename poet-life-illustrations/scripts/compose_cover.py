from __future__ import annotations

import argparse
import html
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageStat

from scripts.lib import find_font, load_timeline
from scripts.validate_timeline import validate_timeline

INK = (31, 31, 31)
PAPER = (247, 244, 236)
NAME_SIZE = 168
POEM_SIZE = 46
NAME_CELL = int(NAME_SIZE * 1.3)
POEM_CELL = int(POEM_SIZE * 1.3)
COL_GAP = 29  # 标点不再落墨后列间墨迹净空会变宽，收紧 3px 维持约 32px 的节奏
# 列距按字面净空算：字形宽 + 净空；字距用 1.3 倍字号（spec 8.5）
COLUMN_PITCH = POEM_SIZE + COL_GAP
PAD = 72
CANVAS = (1080, 1440)
MIN_CONTRAST = 4.5
SCRIM_MARGIN = 24
SENTENCE_MARKS = "，。？！；"
# 竖排时标点落在字格右上角，而不是字格正中
VERTICAL_PUNCT = "，。、；：？！"


def _channel(value: int) -> float:
    c = value / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(rgb: tuple[int, int, int]) -> float:
    r, g, b = (_channel(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg: tuple[int, int, int], bg: tuple[int, int, int]) -> float:
    a, b = relative_luminance(fg), relative_luminance(bg)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


def split_poem(text: str, max_cols: int = 2) -> list[str]:
    """At most two vertical columns (rendered right to left), cut at the punctuation nearest the middle."""
    text = text.strip()
    if not text:
        return [""]
    if len(text) <= 7 or max_cols == 1:
        return [text]
    middle = len(text) / 2
    cuts = [i + 1 for i, ch in enumerate(text) if ch in SENTENCE_MARKS and i + 1 < len(text)]
    cut = min(cuts, key=lambda i: abs(i - middle)) if cuts else round(middle)
    return [text[:cut], text[cut:]]


def _area_box(area: str, total_w: int, total_h: int) -> tuple[int, int, int, int]:
    width, height = CANVAS
    if area.endswith("right"):
        right = width - PAD
        left = right - total_w
    else:
        left = PAD
        right = left + total_w
    if area.startswith("top"):
        top = PAD
        bottom = top + total_h
    else:
        bottom = height - PAD
        top = bottom - total_h
    return int(left), int(top), int(right), int(bottom)


def title_cells(text: str) -> str:
    """封面诗句不画标点：句中标点占一个字位的空格，行末标点直接丢掉。"""
    out = "".join(" " if ch in VERTICAL_PUNCT else ch for ch in text)
    return out.rstrip(" ")


def _draw_vertical(
    draw: ImageDraw.ImageDraw, text: str, cx: int, top: int, cell: int, font
) -> None:
    y = top
    for ch in text:
        if ch == " ":
            y += cell
            continue
        bbox = draw.textbbox((0, 0), ch, font=font)
        w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
        center_x, center_y = cx, y + cell / 2
        draw.text(
            (center_x - w / 2 - bbox[0], center_y - h / 2 - bbox[1]),
            ch,
            font=font,
            fill=INK,
        )
        y += cell


def _mean_rgb(image: Image.Image) -> tuple[int, int, int]:
    return tuple(int(v) for v in ImageStat.Stat(image).mean)


def _add_scrim(image: Image.Image, box: tuple[int, int, int, int]) -> Image.Image:
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    ImageDraw.Draw(overlay).rounded_rectangle(box, radius=36, fill=PAPER + (150,))
    overlay = overlay.filter(ImageFilter.GaussianBlur(24))
    return Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB")


def _open_canvas(background: Path) -> Image.Image:
    with Image.open(background) as opened:
        if opened.size != CANVAS:
            raise ValueError(
                f"封面背景尺寸错误：{background} 实际 {opened.width}×{opened.height}，要求 1080×1440"
            )
        if opened.mode in ("RGBA", "LA") or "transparency" in opened.info:
            rgba = opened.convert("RGBA")
            base = Image.new("RGBA", rgba.size, PAPER + (255,))
            return Image.alpha_composite(base, rgba).convert("RGB")
        return opened.convert("RGB")


def cover_text_html(cover: dict, background_name: str, *, scrim: bool = False) -> str:
    """Overlay layer for machines without a Chinese font; the background is the saved cover."""
    area = cover["title_area"]
    horizontal = "right:72px;" if area.endswith("right") else "left:72px;"
    vertical = "top:72px;" if area.startswith("top") else "bottom:72px;"
    backing = (
        "background:rgba(247,244,236,.62);border-radius:36px;padding:18px 6px;"
        "backdrop-filter:blur(12px);"
        if scrim
        else ""
    )
    columns = "".join(
        f'\n    <div style="font-size:{POEM_SIZE}px;line-height:1.3;'
        f'margin-right:{COL_GAP - (POEM_CELL - POEM_SIZE)}px;">{html.escape(column)}</div>'
        for column in (title_cells(c) for c in split_poem(cover["title_line"]))
    )
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>{html.escape(cover['title_name'])}</title></head>
<body style="margin:0;background:#F7F4EC;">
<div style="position:relative;width:1080px;height:1440px;background:url('{html.escape(background_name)}') center/cover;">
  <div style="position:absolute;{horizontal}{vertical}{backing}writing-mode:vertical-rl;text-orientation:upright;
              font-family:'汇文明朝体','Huiwen Mincho','Songti SC','Source Han Serif SC',serif;color:#1F1F1F;letter-spacing:.12em;">
    <div style="font-size:{NAME_SIZE}px;line-height:1.3;">{html.escape(cover['title_name'])}</div>{columns}
  </div>
</div>
</body></html>
"""


def _title_box(cover: dict, poem_cols: list[str]) -> tuple[int, int, int, int]:
    total_w = NAME_CELL + len(poem_cols) * COLUMN_PITCH
    total_h = max(
        len(cover["title_name"]) * NAME_CELL,
        max(len(column) for column in poem_cols) * POEM_CELL,
    )
    return _area_box(cover["title_area"], total_w, int(total_h))


def compose_cover(
    background: str | Path,
    data: dict,
    out: str | Path,
    *,
    font_path: str | Path | None = None,
    draw_text: bool = True,
) -> tuple[Path, Path | None]:
    background = Path(background)
    out = Path(out)
    image = _open_canvas(background)
    out.parent.mkdir(parents=True, exist_ok=True)

    if not draw_text:
        image.save(out)
        return out, None

    cover = data["cover"]
    poem_cols = [title_cells(col) for col in split_poem(cover["title_line"])]
    box = _title_box(cover, poem_cols)
    needs_scrim = contrast_ratio(INK, _mean_rgb(image.crop(box))) < MIN_CONTRAST

    selected = Path(font_path) if font_path else find_font()
    if selected is not None and not selected.exists():
        raise ValueError(f"字体不存在：{selected}")
    if selected is None:
        image.save(out)
        html_path = out.with_name(f"{out.stem}_text.html")
        html_path.write_text(
            cover_text_html(cover, out.name, scrim=needs_scrim), encoding="utf-8"
        )
        print("WARNING: 未找到中文字体；已输出无字封面和 cover_text.html 叠字层")
        return out, html_path

    if needs_scrim:
        width, height = CANVAS
        image = _add_scrim(
            image,
            (
                max(0, box[0] - SCRIM_MARGIN),
                max(0, box[1] - SCRIM_MARGIN),
                min(width, box[2] + SCRIM_MARGIN),
                min(height, box[3] + SCRIM_MARGIN),
            ),
        )

    draw = ImageDraw.Draw(image)
    name_font = ImageFont.truetype(str(selected), NAME_SIZE)
    poem_font = ImageFont.truetype(str(selected), POEM_SIZE)
    name_cx = box[2] - NAME_CELL // 2
    _draw_vertical(draw, cover["title_name"], name_cx, box[1], NAME_CELL, name_font)

    poem_cx = name_cx - NAME_SIZE / 2 - COL_GAP - POEM_SIZE / 2
    for index, column in enumerate(poem_cols):
        cx = int(poem_cx - index * COLUMN_PITCH)
        _draw_vertical(draw, column, cx, box[1], POEM_CELL, poem_font)

    image.save(out)
    return out, None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="合成封面竖排标题")
    parser.add_argument("timeline")
    parser.add_argument("--background", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--font")
    parser.add_argument("--no-text", action="store_true")
    args = parser.parse_args(argv)

    try:
        data = load_timeline(args.timeline)
        image_path, html_path = compose_cover(
            args.background,
            data,
            args.out,
            font_path=args.font,
            draw_text=not args.no_text,
        )
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}")
        return 1
    print(f"cover: {image_path}")
    if html_path:
        print(f"overlay: {html_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
