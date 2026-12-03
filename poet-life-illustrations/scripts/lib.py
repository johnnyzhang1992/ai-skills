from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
HAN_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")


class _StrictLoader(yaml.SafeLoader):
    """PyYAML 默认让重复字段后值悄悄覆盖前值；时间线是唯一事实源，必须当场报错。"""


def _no_duplicate_mapping(loader, node, deep=False):
    seen = set()
    for key_node, _ in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in seen:
            raise ValueError(
                f"timeline 有重复字段：{key}（第 {key_node.start_mark.line + 1} 行）"
            )
        seen.add(key)
    return yaml.SafeLoader.construct_mapping(loader, node, deep)


_StrictLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _no_duplicate_mapping
)


def load_timeline(path: str | Path) -> dict[str, Any]:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"timeline 不存在：{p}")
    data = yaml.load(p.read_text(encoding="utf-8"), Loader=_StrictLoader)
    if not isinstance(data, dict):
        raise ValueError(f"timeline 顶层必须是对象：{p}")
    return data


def han_count(text: str) -> int:
    return len(HAN_RE.findall(text or ""))


def ordered_scenes(data: dict[str, Any]) -> list[dict[str, Any]]:
    def key(scene: dict[str, Any]) -> tuple[int, int, str]:
        month = scene.get("month")
        return (
            int(scene["year"]),
            int(month) if month is not None else 99,
            str(scene["id"]),
        )

    return sorted(data["scenes"], key=key)


def stage_for_year(character: dict[str, Any], year: int) -> dict[str, Any]:
    for stage in character["stages"]:
        start, end = stage["year_range"]
        if int(start) <= int(year) <= int(end):
            return stage
    raise KeyError(f"{year} 不在任何角色年龄段内")


def _primary_place(scene: dict[str, Any]) -> dict[str, Any]:
    """Return the scene's main place; spec 5.1 allows an object or an object list."""
    place = scene.get("place")
    if isinstance(place, dict):
        return place
    if isinstance(place, list):
        for item in place:
            if isinstance(item, dict) and item:
                return item
        raise ValueError(
            f"scene.place 列表为空或没有有效地点对象：{scene.get('id')!r}"
        )
    raise ValueError(
        f"scene.place 必须是对象或对象列表：{scene.get('id')!r}"
    )


def scene_meta(scene: dict[str, Any], index: int) -> str:
    month = scene.get("month")
    month_text = f"{int(month)}月" if month is not None else ""
    return (
        f"{index:02d} · {scene['era_year']} · "
        f"{int(scene['year'])}年{month_text} · {_primary_place(scene)['ancient']}"
    )


def scene_image_name(scene: dict[str, Any], index: int) -> str:
    return f"{index:02d}_{scene['id']}.png"


def ensure_dir(path: str | Path) -> Path:
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def font_candidates() -> list[Path]:
    home = Path.home()
    return [
        home / "Library/Fonts/汇文明朝体.ttf",
        home / "Library/Fonts/SourceHanSerifSC-Regular.otf",
        Path("/System/Library/Fonts/Supplemental/Songti.ttc"),
        Path("/System/Library/Fonts/STHeiti Medium.ttc"),
    ]


def find_font() -> Path | None:
    for path in font_candidates():
        if path.exists():
            return path
    return None
