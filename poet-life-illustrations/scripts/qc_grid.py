"""把一批图拼成一张带序号的接触表。

出图后不要逐张读原图：先拼接触表看一遍，只在表上判定哪几张不合格，
再单独读那几张。36 张图从 36 次读图压到 1 次。

两种命名都认：`07_xxx.png`（写实线）与 `p1_1.png`（四格线的 panels 目录）。
排序按「页号 → 格号」自然序，不会出现 p10 排在 p2 前面。

用法：
    python -m scripts.qc_grid build/du-fu/comic/panels --cols 4 --thumb 240
    python -m scripts.qc_grid build/du-fu/images --from 7 --to 12 --out /tmp/mid.png
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

LABEL_FONTS = (
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/Library/Fonts/Arial.ttf",
)


def _font(size: int) -> ImageFont.ImageFont:
    for path in LABEL_FONTS:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


_KEY = re.compile(r"^(?:p(\d+)|(\d+))[_\-][a-z]?(\d+)$", re.IGNORECASE)


def _key(path: Path) -> tuple[int, int] | None:
    """`p1_1` 与 `07_s05` 都解析成 (页号, 格号)；不符合命名返回 None。"""
    match = _KEY.match(path.stem)
    if not match:
        return None
    page = int(match.group(1) or match.group(2))
    return page, int(match.group(3))


def collect(folder: Path) -> list[Path]:
    kept = [(_key(p), p) for p in folder.glob("*.png")]
    return [p for key, p in sorted((it for it in kept if it[0]), key=lambda it: it[0])]


def build(
    files: list[Path],
    out: Path,
    *,
    cols: int = 6,
    thumb: int = 240,
    labels: bool = True,
) -> tuple[int, int]:
    if not files:
        raise ValueError("目录里没有 [00-99]_xxx.png 这类文件")
    cols = max(1, min(cols, len(files)))
    rows = (len(files) + cols - 1) // cols
    cell_w, cell_h = thumb, thumb * 4 // 3
    canvas = Image.new("RGB", (cell_w * cols, cell_h * rows), (246, 242, 234))
    draw = ImageDraw.Draw(canvas)
    font = _font(max(14, thumb // 9))
    for i, path in enumerate(files):
        image = Image.open(path).convert("RGB")
        image.thumbnail((cell_w, cell_h), Image.LANCZOS)
        row, col = divmod(i, cols)
        canvas.paste(
            image,
            (col * cell_w + (cell_w - image.width) // 2, row * cell_h + (cell_h - image.height) // 2),
        )
        if labels:
            page, idx = _key(path) or (0, 0)
            tag = f"{page:02d}.{idx}"
            x, y = col * cell_w + 5, row * cell_h + 4
            box = draw.textbbox((0, 0), tag, font=font)
            draw.rectangle([x - 3, y - 2, x + box[2] + 3, y + box[3] + 2], fill=(252, 250, 244))
            draw.text((x, y), tag, font=font, fill=(150, 60, 50))
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out)
    return canvas.size


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="生成带序号的接触表")
    parser.add_argument("dir", help="图片目录")
    parser.add_argument("--out", help="输出路径，默认 <dir>/../qc-grid.png")
    parser.add_argument("--cols", type=int, default=6)
    parser.add_argument("--thumb", type=int, default=240, help="单格宽度（像素）")
    parser.add_argument("--from", dest="start", help="起始序号，如 07")
    parser.add_argument("--to", dest="end", help="结束序号，如 12")
    parser.add_argument("--no-labels", action="store_true")
    args = parser.parse_args(argv)

    folder = Path(args.dir)
    files = collect(folder)
    if args.start:
        files = [f for f in files if _key(f)[0] >= int(args.start)]
    if args.end:
        files = [f for f in files if _key(f)[0] <= int(args.end)]
    out = Path(args.out) if args.out else folder.parent / "qc-grid.png"

    try:
        size = build(
            files, out, cols=args.cols, thumb=args.thumb, labels=not args.no_labels
        )
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}")
        return 1

    print(f"{out}  {size[0]}×{size[1]}  共 {len(files)} 张：")
    print("  " + "  ".join(f"{p:02d}.{i}" for p, i in (_key(f) for f in files)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
