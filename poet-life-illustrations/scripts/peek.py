"""生成小尺寸副本，专供读图复核。

原图 1080×1440 直接读约 2400 token；压到 800 宽约 1100，600 宽约 640。
判断「脸对不对、尺度对不对」用 800 足够，只在需确认细节时才开原图。
接触表（qc_grid）看整批，peek 看单张，两个都不必读原图。

用法：
    python -m scripts.peek build/du-fu/images/05_s05.png
    python -m scripts.peek build/du-fu/images/0*.png --width 600
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image


def shrink(src: Path, dst: Path, width: int) -> tuple[int, int]:
    image = Image.open(src).convert("RGB")
    if image.width > width:
        height = round(image.height * width / image.width)
        image = image.resize((width, height), Image.LANCZOS)
    dst.parent.mkdir(parents=True, exist_ok=True)
    image.save(dst, optimize=True)
    return image.size


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="生成复核用小图")
    parser.add_argument("sources", nargs="+", help="原图路径，支持通配（由 shell 展开）")
    parser.add_argument("--width", type=int, default=800)
    parser.add_argument("--out", help="输出目录，默认 <原图目录>/.peek")
    args = parser.parse_args(argv)

    for raw in args.sources:
        src = Path(raw)
        if not src.is_file():
            print(f"ERROR: 找不到 {src}")
            return 1
        out_dir = Path(args.out) if args.out else src.parent / ".peek"
        dst = out_dir / src.name
        try:
            size = shrink(src, dst, args.width)
        except OSError as exc:
            print(f"ERROR: {src} — {exc}")
            return 1
        print(f"{dst}  {size[0]}×{size[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
