from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from scripts.lib import ensure_dir, find_font, font_candidates, load_timeline, ordered_scenes, scene_image_name, scene_meta
from scripts.validate_timeline import validate_timeline

PAPER = (247, 244, 236)
INK = (31, 31, 31)
MUTED = (107, 100, 88)
CINNABAR = (155, 58, 47)
RULE = (216, 210, 196)
CONTENT_WIDTH = 1080  # 画面与正文共用一列，等于叙事图原始宽度，不随文案增减而缩放
MARGIN = 56
BASE_WIDTH = CONTENT_WIDTH + MARGIN * 2
BODY_SIZE = 34
BODY_LEADING = 58
HEAD_SIZE = 48
META_SIZE = 24
QUOTE_SIZE = 32
QUOTE_LEADING = 54
FOOT_SIZE = 24


def _load_font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size)


def _body_font_path() -> Path:
    candidates = font_candidates()
    if len(candidates) > 1 and candidates[1].exists():
        return candidates[1]
    if candidates and candidates[0].exists():
        return candidates[0]
    raise FileNotFoundError("没有可用的中文字体")


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> list[str]:
    lines: list[str] = []
    line = ""
    for ch in text:
        if ch == "\n":
            lines.append(line)
            line = ""
            continue
        if draw.textlength(line + ch, font=font) <= max_width:
            line += ch
        else:
            lines.append(line)
            line = ch
    if line:
        lines.append(line)
    return lines


def _block_height(draw, text, font, max_width, leading) -> int:
    return len(_wrap(draw, text, font, max_width)) * leading


def _card_size(needed: int) -> tuple[int, int]:
    """卡面必须严格 3:4：画面不缩，文案变长就加宽，多出的宽度当左右留白。"""
    height = max(needed, BASE_WIDTH * 4 // 3)
    height = -(-height // 4) * 4
    return height * 3 // 4, height


def compose_card(
    scene: dict,
    index: int,
    image_path: Path,
    out_path: Path,
    *,
    heading_font_path: Path,
    body_font_path: Path,
    meta_override: str | None = None,
) -> Path:
    image = Image.open(image_path).convert("RGB")
    image = image.resize(
        (CONTENT_WIDTH, int(CONTENT_WIDTH * 4 / 3)), Image.LANCZOS
    )  # 画面永远保持 1080×1440 原尺寸，卡面靠加宽凑 3:4

    heading_font = _load_font(heading_font_path, HEAD_SIZE)
    body_font = _load_font(body_font_path, BODY_SIZE)
    meta_font = _load_font(body_font_path, META_SIZE)
    quote_font = _load_font(body_font_path, QUOTE_SIZE)
    foot_font = _load_font(body_font_path, FOOT_SIZE)

    probe = Image.new("RGB", (CONTENT_WIDTH, 10), PAPER)
    draw = ImageDraw.Draw(probe)

    head_text = scene["copy"]["heading"]
    body_text = scene["copy"]["body"]
    meta_text = meta_override if meta_override is not None else scene_meta(scene, index)
    works = scene.get("works") or []
    quote_text = works[0]["quote"] if works else ""
    source_text = f"——{works[0]['title']}" if works else ""
    heading_h = HEAD_SIZE + 18
    body_h = _block_height(draw, body_text, body_font, CONTENT_WIDTH, BODY_LEADING)
    quote_h = _block_height(draw, quote_text, quote_font, CONTENT_WIDTH - 28, QUOTE_LEADING) if quote_text else 0

    disclaimer = scene["copy"].get("disclaimer", "")
    disclaimer_h = _block_height(draw, disclaimer, foot_font, CONTENT_WIDTH, FOOT_SIZE + 8) if disclaimer else 0
    source_h = FOOT_SIZE + 10 if source_text else 0

    needed = (
        MARGIN
        + (META_SIZE + 22 if meta_text else 0)
        + heading_h
        + image.height
        + 32
        + body_h
        + (24 + quote_h + source_h if quote_text else 0)
        + disclaimer_h
        + MARGIN
    )
    width, height = _card_size(needed)
    x = (width - CONTENT_WIDTH) // 2
    canvas = Image.new("RGB", (width, height), PAPER)
    draw = ImageDraw.Draw(canvas)

    y = MARGIN
    if meta_text:
        label, rest = meta_text[:2], meta_text[2:]
        draw.text((x, y), label, font=meta_font, fill=CINNABAR)
        draw.text((x + 46, y), rest, font=meta_font, fill=MUTED)
        y += META_SIZE + 22
    draw.text((x, y), head_text, font=heading_font, fill=INK)
    y += heading_h
    canvas.paste(image, (x, y))
    y += image.height + 32
    if body_text:
        for line in _wrap(draw, body_text, body_font, CONTENT_WIDTH):
            draw.text((x, y), line, font=body_font, fill=INK)
            y += BODY_LEADING
    if quote_text:
        y += 12
        quote_lines = _wrap(draw, quote_text, quote_font, CONTENT_WIDTH - 28)
        quote_top = y
        for line in quote_lines:
            draw.text((x + 22, y), line, font=quote_font, fill=INK)
            y += QUOTE_LEADING
        draw.line([(x, quote_top + 4), (x, y - QUOTE_LEADING + QUOTE_SIZE)], fill=INK, width=3)
        if source_text:
            draw.text((x + CONTENT_WIDTH, y - 4), source_text, font=foot_font, fill=MUTED, anchor="ra")
            y += source_h
    if disclaimer:
        y += 4
        for line in _wrap(draw, disclaimer, foot_font, CONTENT_WIDTH):
            draw.text((x, y), line, font=foot_font, fill=MUTED)
            y += FOOT_SIZE + 8
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)
    return out_path


def compose_all(data: dict, image_dir: Path, out_dir: Path) -> list[Path]:
    errors = validate_timeline(data)
    if errors:
        raise ValueError("timeline 校验失败：" + "；".join(errors))
    image_dir = Path(image_dir)
    out_dir = ensure_dir(out_dir)
    heading_font = find_font()
    if heading_font is None:
        raise FileNotFoundError("没有可用的标题中文字体")
    body_font = _body_font_path()

    article = data.get("article") or {}
    ordered = ordered_scenes(data)
    outputs: list[Path] = []

    cover_src = image_dir / "00_cover.png"
    if not cover_src.exists():
        raise FileNotFoundError(f"缺少封面：{cover_src}")
    cover_scene = {
        "copy": {
            "heading": article.get("title", data["poet"]["name"]),
            "body": article.get("intro", ""),
            "disclaimer": "",
        },
        "works": [],
    }
    outputs.append(
        compose_card(
            cover_scene,
            0,
            cover_src,
            out_dir / "00_cover.png",
            heading_font_path=heading_font,
            body_font_path=body_font,
            meta_override="",
        )
    )
    for index, scene in enumerate(ordered, start=1):
        src = image_dir / scene_image_name(scene, index)
        if not src.exists():
            raise FileNotFoundError(f"缺少图片：{src}")
        outputs.append(
            compose_card(
                scene,
                index,
                src,
                out_dir / scene_image_name(scene, index),
                heading_font_path=heading_font,
                body_font_path=body_font,
            )
        )
    return outputs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="生成图文结合的竖幅成品卡（画面在上、文案在下）")
    parser.add_argument("timeline")
    parser.add_argument("--images", required=True, help="图片目录，含 00_cover.png 与 NN_id.png")
    parser.add_argument("--out", required=True, help="输出目录")
    args = parser.parse_args(argv)

    try:
        data = load_timeline(args.timeline)
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}")
        return 2
    try:
        outputs = compose_all(data, Path(args.images), Path(args.out))
    except (FileNotFoundError, ValueError) as exc:
        print(f"ERROR: {exc}")
        return 1
    for path in outputs:
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())