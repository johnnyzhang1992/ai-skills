from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image

# 出图为 2:3（1024×1536），最终要 3:4（1080×1440）。
# 取顶部 88.9% 的高度即得 3:4，底部 11.1% 连同右下角水印一起丢掉。
CROP_RATIO = 8 / 9
TARGET = (1080, 1440)


def normalize_image(src: str | Path, dst: str | Path) -> Path:
    """裁掉底部水印带并统一为 1080×1440 sRGB。"""
    src_path = Path(src)
    dst_path = Path(dst)
    with Image.open(src_path) as image:
        image = image.convert("RGB")
        width, height = image.size
        crop_height = round(width * 4 / 3)
        if crop_height > height:
            crop_height = round(height * CROP_RATIO)
        image = image.crop((0, 0, width, crop_height))
        if image.size != TARGET:
            image = image.resize(TARGET, Image.LANCZOS)
        dst_path.parent.mkdir(parents=True, exist_ok=True)
        image.save(dst_path, format="PNG")
    return dst_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="裁切水印并统一为 1080×1440")
    parser.add_argument("inputs", nargs="+", help="待处理图片")
    parser.add_argument("--out", help="输出目录；省略时原地覆盖")
    parser.add_argument("--name", help="单文件输出名（仅一个输入时可用）")
    args = parser.parse_args(argv)

    out_dir = Path(args.out) if args.out else None
    if args.name and len(args.inputs) != 1:
        print("--name 只能配合单个输入使用", file=sys.stderr)
        return 2

    for raw in args.inputs:
        src = Path(raw)
        if out_dir is not None:
            dst = out_dir / (args.name or src.name)
        else:
            dst = src
        normalize_image(src, dst)
        print(f"{src.name} -> {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
