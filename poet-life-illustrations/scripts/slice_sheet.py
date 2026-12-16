"""把一张 2×2 四格拼版图切成 4 张 panel 插画。

用法：
    .venv/bin/python -m scripts.slice_sheet <拼版图.png> --page p8 \
        --out build/<slug>/comic/panels

出图模式 B（一页一张拼版图）专用。做三件事：
1. 按整图正中横竖各一刀，切成 2×2 四等份；
2. 平台水印固定在整图右下角（即右下格右下），用「高斯模糊 + 渐隐到米白纸底」抹掉；
3. 每片右边补 7%、下边补 9% 的边缘像素。compose_comic 的 _trim_watermark
   会裁掉右 7% / 下 9%，补边正好被裁掉，原格内容完整保留 —— 无需改合成脚本。

输出 <page>_1.png … <page>_4.png，命名与单格模式完全一致，合成器无感。
"""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageFilter

TRIM_RIGHT = 0.070
TRIM_BOTTOM = 0.090
WM_W = 0.20  # 外圈处理区宽度占比（水印本体约 13% × 11%）
WM_H = 0.15
KB_W = 0.14  # 水印本体宽度占比（含余量）
KB_H = 0.12  # 水印本体高度占比（含余量）
PAPER = (251, 247, 239)


def _erase_watermark(tile: Image.Image) -> Image.Image:
    """把右下角平台水印糊掉并淡出到米白纸底。

    2026-12-10 修改：旧版对整块 24%×15% 区域叠渐隐蒙版，在画框内会显出
    一块边界很直的浅色矩形（张炎册水田那格尤其明显，像贴了张纸）。改为
    双重处理：①水印本体那一小块（KB_W×KB_H，贴着右下角）重度模糊后仍
    渐隐到纸色；②其外侧一圈只做轻度模糊，不渐隐纸色。这样抹得干净，
    又不会在画面里划出一块矩形。
    """
    w, h = tile.size
    bw, bh = int(w * WM_W), int(h * WM_H)
    if bw < 4 or bh < 4:
        return tile
    # ①外圈：轻模糊，保持画面色调
    outer = (w - bw, h - bh, w, h)
    tile.paste(tile.crop(outer).filter(ImageFilter.GaussianBlur(10)), outer)
    # ②内圈：水印本体，模糊后渐隐到纸底
    kw, kh = int(w * KB_W), int(h * KB_H)
    if kw < 4 or kh < 4:
        return tile
    box = (w - kw, h - kh, w, h)
    region = tile.crop(box).filter(ImageFilter.GaussianBlur(16))
    mask = Image.new("L", (kw, kh), 0)
    px = mask.load()
    for y in range(kh):
        for x in range(kw):
            t = ((x / kw) + (y / kh)) / 2
            px[x, y] = int(235 * min(1.0, max(0.0, (t - 0.05) / 0.55)) ** 0.9)
    region.paste(Image.new("RGB", (kw, kh), PAPER), (0, 0), mask)
    tile.paste(region, box)
    return tile


def _pad_for_trim(tile: Image.Image) -> Image.Image:
    """右侧 / 底部补米白纸底，抵消合成器的裁水印。

    补边在合成时会被 `_trim_watermark` 整条裁掉，内容根本不显示，所以不能
    复制边缘像素拉伸：拼版图若在分割线附近画了深色地面或一道黑边，拉伸后
    会变成整条黑带／彩色色条（2026-11-15 苏轼册踩过）。纸底填充是安全的。
    """
    w, h = tile.size
    pw, ph = round(w / (1 - TRIM_RIGHT)), round(h / (1 - TRIM_BOTTOM))
    pad = Image.new("RGB", (pw, ph), PAPER)
    pad.paste(tile, (0, 0))
    return pad


def slice_sheet(src: Path, page: str, out: Path, erase_wm: bool = True) -> list[Path]:
    with Image.open(src) as opened:
        im = opened.convert("RGB")
    w, h = im.size
    cw, ch = w // 2, h // 2
    boxes = [
        (0, 0, cw, ch),
        (cw, 0, w, ch),
        (0, ch, cw, h),
        (cw, ch, w, h),
    ]
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for i, box in enumerate(boxes, 1):
        tile = im.crop(box)
        if i == 4 and erase_wm:
            tile = _erase_watermark(tile)
        tile = _pad_for_trim(tile)
        dst = out / f"{page}_{i}.png"
        tile.save(dst)
        written.append(dst)
    return written


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="2×2 四格拼版图切片")
    ap.add_argument("src", help="拼版图路径")
    ap.add_argument("--page", required=True, help="页 id，如 p8")
    ap.add_argument("--out", required=True, help="panels 输出目录")
    ap.add_argument("--keep-watermark", action="store_true", help="不做右下角水印修补")
    args = ap.parse_args(argv)
    files = slice_sheet(Path(args.src), args.page, Path(args.out), not args.keep_watermark)
    print(f"{args.page}: 切片 {len(files)} 张 → {args.out}")
    for f in files:
        with Image.open(f) as im:
            print(f"  {f.name}  {im.size}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
