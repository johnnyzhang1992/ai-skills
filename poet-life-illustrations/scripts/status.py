"""一条命令看全套进度：场次、年龄、景别、参考图、已出图情况。

替代逐次 `grep timeline.yaml` 与 `ls images/`——这两件事每轮至少要跑三五次。

用法：
    python -m scripts.status build/du-fu/timeline.yaml
    python -m scripts.status build/du-fu/timeline.yaml --images build/du-fu/images --character build/du-fu/character
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from scripts.lib import load_timeline, ordered_scenes, scene_image_name, stage_for_year

HEADER = ("#", "id", "年", "年龄", "景别", "标题", "参考", "图")


def build_table(data: dict, images: Path | None) -> tuple[list[tuple[str, ...]], dict[str, int], list[str]]:
    character = data["character"]
    rows: list[tuple[str, ...]] = []
    scales: dict[str, int] = {}
    missing: list[str] = []
    for index, scene in enumerate(ordered_scenes(data), start=1):
        stage = stage_for_year(character, scene["year"])
        scale = str(scene.get("scale") or "-")
        scales[scale] = scales.get(scale, 0) + 1
        name = scene_image_name(scene, index)
        state = "-"
        if images is not None:
            exists = (images / name).exists()
            state = "✓" if exists else "缺"
            if not exists:
                missing.append(name)
        rows.append(
            (
                f"{index:02d}",
                str(scene["id"]),
                str(scene["year"]),
                str(scene.get("age")),
                scale,
                str(scene["title"]),
                Path(str(stage["reference"])).name,
                state,
            )
        )
    return rows, scales, missing


def character_assets(data: dict, root: Path) -> list[tuple[str, bool]]:
    character = data["character"]
    paths: list[str] = []
    for key in ("front", "three_quarter", "profile"):
        value = character["face_canon"].get(key)
        if value and value not in paths:
            paths.append(value)
    for stage in character.get("stages") or []:
        for key in ("reference", "cover_reference"):
            value = stage.get(key)
            if value and value not in paths:
                paths.append(value)
    return [(p, (root / p).exists()) for p in paths]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="查看时间线进度与资产状态")
    parser.add_argument("timeline")
    parser.add_argument("--images", help="图片目录，给出则统计已出/未出")
    parser.add_argument("--character", help="角色资产目录（build/<slug>）")
    parser.add_argument("--out", help="可选：把这张表另存为 md")
    args = parser.parse_args(argv)

    data = load_timeline(args.timeline)
    images = Path(args.images) if args.images else None
    rows, scales, missing = build_table(data, images)

    lines = [" | ".join(HEADER), " | ".join("---" for _ in HEADER)]
    lines += [" | ".join(row) for row in rows]
    lines.append("")
    total = len(rows)
    lines.append(f"共 {total} 场；景别：" + "、".join(f"{k} {v}" for k, v in sorted(scales.items())))
    if images is not None:
        lines.append(f"已出图 {total - len(missing)}/{total}" + ("；缺：" + "、".join(missing) if missing else ""))
    if args.character:
        assets = character_assets(data, Path(args.character))
        lines.append("角色资产：" + " | ".join(f"{p} {'✓' if ok else '缺'}" for p, ok in assets))
        lacking = [p for p, ok in assets if not ok]
        if lacking:
            lines.append("待补：" + "、".join(lacking))

    text = "\n".join(lines)
    print(text)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
