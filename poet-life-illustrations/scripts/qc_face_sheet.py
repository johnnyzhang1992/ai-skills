from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

PAPER = (247, 244, 236)
INK = (31, 31, 31)
THUMB = (216, 288)
GAP = 16
LABEL_H = 24


def _paths(image_dir: Path) -> list[Path]:
    image_dir = Path(image_dir)
    if not image_dir.exists():
        raise FileNotFoundError(f"图片目录不存在：{image_dir}")
    paths = sorted(image_dir.glob("*.png"))
    if not paths:
        raise FileNotFoundError(f"图片目录里没有 PNG：{image_dir}")
    return paths


def make_sheet(image_dir: str | Path, out: str | Path, cols: int = 5) -> Path:
    paths = _paths(Path(image_dir))
    out = Path(out)
    rows = math.ceil(len(paths) / cols)
    width = GAP + cols * (THUMB[0] + GAP)
    height = GAP + rows * (THUMB[1] + LABEL_H + GAP)
    sheet = Image.new("RGB", (width, height), PAPER)
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=13)
    for index, path in enumerate(paths):
        row, col = divmod(index, cols)
        x = GAP + col * (THUMB[0] + GAP)
        y = GAP + row * (THUMB[1] + LABEL_H + GAP)
        with Image.open(path) as image:
            face = image.convert("RGB").crop((270, 60, 810, 720)).resize(THUMB, Image.LANCZOS)
            sheet.paste(face, (x, y))
        draw.rectangle([x, y, x + THUMB[0], y + THUMB[1]], outline=(31, 31, 31))
        draw.text((x, y + THUMB[1] + 4), path.name, fill=INK, font=font)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return out


def write_report(image_dir: str | Path, out: str | Path) -> Path:
    paths = _paths(Path(image_dir))
    out = Path(out)
    lines = [
        "# QC Report",
        "",
        "| 图片 | 尺寸 | 史实 | 人物 | 道具 | 风格 | 文字 | 结论 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for path in paths:
        with Image.open(path) as image:
            size = f"{image.width}×{image.height}"
        lines.append(f"| {path.name} | {size} | 待检 | 待检 | 待检 | 待检 | 待检 | 待检 |")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="生成脸部接触表与 QC 报告骨架")
    parser.add_argument("images")
    parser.add_argument("--out", required=True)
    parser.add_argument("--report")
    parser.add_argument("--cols", type=int, default=5)
    args = parser.parse_args(argv)

    try:
        sheet = make_sheet(args.images, args.out, cols=args.cols)
        print(f"sheet: {sheet}")
        if args.report:
            report = write_report(args.images, args.report)
            print(f"report: {report}")
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
