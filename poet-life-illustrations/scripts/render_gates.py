from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from scripts.lib import (
    han_count,
    load_timeline,
    ordered_scenes,
    scene_meta,
    stage_for_year,
    _primary_place,
)
from scripts.validate_timeline import validate_timeline

TYPE_LABELS = {"fact": "史实", "composite": "复合", "artistic": "艺术演绎"}


def _sources_label(sources: list[str]) -> str:
    return "、".join(str(source) for source in sources) if sources else "无"


def _place_text(place: dict[str, Any]) -> str:
    modern = place.get("modern")
    return f"{place['ancient']}（{modern}）" if modern else str(place["ancient"])


def _place_label(scene: dict[str, Any]) -> str:
    return _place_text(_primary_place(scene))


def _work_label(work: dict[str, Any]) -> str:
    quote = str(work.get("quote") or "")
    tag = "节选" if han_count(quote) > 120 else "全文"
    return f"{work.get('title', '')}（{tag}）{quote}"


def render_gate_a(data: dict[str, Any]) -> str:
    poet = data["poet"]
    scenes = ordered_scenes(data)
    cover = data["cover"]
    article = data["article"]
    lines: list[str] = [
        f"# 门禁 A：事实、节点与文案确认 · {poet['name']}",
        "",
        f"- 诗人：{poet['name']}（{poet['dynasty']}，{poet['birth_year']}–{poet['death_year']}，"
        f"{_place_text(poet['birth_place'])}）",
        f"- 朝代卡：{data['era']['ref']}；叙事场景共 {len(scenes)} 场；封面场景 "
        f"{cover['scene_id']}",
        "",
        "## 来源",
        "",
    ]
    for source in data["sources"]:
        lines.append(f"- {source['id']}｜{source.get('type', '')}｜{source['title']}")
    lines += ["", "## 章节", ""]
    for chapter in data["chapters"]:
        breather = chapter.get("breather")
        tail = f"｜过场句：{breather}" if breather else ""
        lines.append(f"- {chapter['id']}｜{chapter['title']}｜{chapter['summary']}{tail}")

    lines += ["", "## 逐场清单", ""]
    for index, scene in enumerate(scenes, 1):
        copy = scene.get("copy") or {}
        body = str(copy.get("body") or "")
        flags = []
        if scene.get("disputed"):
            flags.append("存疑")
        if scene.get("year_approx"):
            flags.append("年份为约计")
        lines += [
            f"### {index:02d} · {scene['id']} · {scene['title']}",
            "",
            f"- 时间：{scene_meta(scene, index)}｜{scene['age']}岁｜"
            f"第 {scene['chapter']} 章｜{TYPE_LABELS.get(scene['type'], scene['type'])}",
            f"- 事件：{'；'.join(scene.get('events') or [])}",
            f"- 地点：{_place_label(scene)}",
            f"- 同行：{'、'.join(scene.get('companions') or []) or '无'}",
            f"- 手持道具：{'、'.join(scene.get('props') or []) or '空手'}",
            f"- 构图：{scene['composition']}",
            f"- 氛围/运镜：{scene['mood']} / {scene['motion']}",
        ]
        for work in scene.get("works") or []:
            lines.append(f"- 引文：{_work_label(work)}")
        lines.append(f"- 依据：{_sources_label(scene.get('evidence') or [])}")
        if flags:
            lines.append(f"- 标注：{'；'.join(flags)}")
        lines += [
            f"- 文案标题：{copy.get('heading', '')}",
            f"- 文案正文（{han_count(body)} 字）：{body}",
        ]
        if copy.get("disclaimer"):
            lines.append(f"- 本场免责：{copy['disclaimer']}")
        lines.append("")

    lines += [
        "## 封面",
        "",
        f"- 场景：{cover['scene_id']}｜名句：{cover['title_line']}（{cover['title_source']}）",
        f"- 姓名：{cover['title_name']}｜文字区：{cover['title_area']}｜"
        f"道具：{'、'.join(cover.get('props') or []) or '无'}｜印章：{cover.get('seal', False)}",
        "",
        "## 文章",
        "",
        f"- 标题：{article['title']}",
        f"- 引言：{article['intro']}",
        f"- 结语：{article['ending']}",
        f"- 形象说明：{article['portrait_note']}",
        f"- 脚注：{article['footer_note']}",
        "",
        "## 确认清单",
        "",
        "- [ ] 年份、年号、地点、年龄无误；约计与存疑已标注",
        "- [ ] 节点取舍与章节分组符合预期",
        "- [ ] 封面名句与封面场景匹配",
        "- [ ] 文案标题 4–8 字、正文 60–120 字，口径一致",
        "- [ ] 手持道具只出现在声明过的场景；composition 与 props 不冲突",
        "- [ ] 引文全文/节选判断正确，出处可查",
        "",
        "门禁 A 通过后进入形象与构图阶段。",
    ]
    return "\n".join(lines) + "\n"


def _asset_note(rel: str, asset_dir: Path | None) -> str:
    if asset_dir is None or not rel:
        return ""
    exists = (asset_dir / rel).exists()
    return "　已生成" if exists else "　缺失"


def render_gate_b(
    data: dict[str, Any], *, asset_dir: str | Path | None = None
) -> str:
    poet = data["poet"]
    character = data["character"]
    face = character["face"]
    cover = data["cover"]
    base = Path(asset_dir) if asset_dir is not None else None
    cover_scene = next(
        scene for scene in data["scenes"] if scene["id"] == cover["scene_id"]
    )
    cover_stage = stage_for_year(character, cover_scene["year"])

    lines: list[str] = [
        f"# 门禁 B：形象与构图确认 · {poet['name']}",
        "",
        f"- 画像置信度：{character['portrait_confidence']}",
        "",
        "## 参考画像",
        "",
    ]
    for ref in character.get("portrait_refs") or []:
        lines.append(
            f"- {ref.get('tier', '')}｜{ref['title']}｜{ref.get('note', '')}"
        )
    likeness = character.get("likeness") or {}
    lines += [
        "",
        f"- 可考：{'、'.join(likeness.get('attested') or [])}",
        f"- 推断：{'、'.join(likeness.get('inferred') or [])}（推断项按时代特征塑造，需在文中说明）",
        "",
        "## face_canon 三视图",
        "",
    ]
    for view, rel in (character.get("face_canon") or {}).items():
        lines.append(f"- {view}：{rel}{_asset_note(rel, base)}")
    lines += [
        "",
        "## 骨相与恒定特征",
        "",
        f"- 五官：{face['shape']}；{face['eyes']}；{face['nose']}；{face['mouth']}；"
        f"{face['hairline']}；{face['marks']}",
        f"- 须发基线：{face['beard']}",
        f"- 必须保留：{'、'.join(character.get('constants') or [])}",
        "",
        "## 阶段定妆图",
        "",
    ]
    for stage in character["stages"]:
        start, end = stage["year_range"]
        lines += [
            f"### {stage['id']}（{int(start)}–{int(end)}）",
            "",
            f"- 脸：{stage['face']}",
            f"- 发/冠：{stage['hair']}｜须：{stage['beard']}",
            f"- 袍：{stage['robe']}｜配件：{stage['accessories']}",
            f"- 定妆图：{stage['reference']}{_asset_note(stage['reference'], base)}",
        ]
        cover_reference = stage.get("cover_reference")
        if cover_reference:
            lines.append(
                f"- 封面参考：{cover_reference}{_asset_note(cover_reference, base)}"
            )
        lines.append("")
    lines += [
        "## 封面构图",
        "",
        f"- 场景：{cover['scene_id']} {cover_scene['title']}｜阶段：{cover_stage['id']}",
        f"- 构图：{cover_scene['composition']}",
        f"- 文字区：{cover['title_area']}｜道具：{'、'.join(cover.get('props') or []) or '无'}"
        f"｜印章：{cover.get('seal', False)}",
        "",
        "## 确认清单",
        "",
        "- [ ] 三视图之间骨相、痣记、须发一致",
        "- [ ] 每张定妆图与所在阶段的脸型、冠发、袍色匹配",
        "- [ ] 服饰器物形制符合朝代卡，跨场景不漂移",
        "- [ ] 封面构图留出文字区，不与主体重叠",
        "- [ ] 与参考画像的相似度口径可接受（可考项优先，推断项不夸大）",
        "",
        "门禁 B 未通过不批量出图。",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="生成门禁 A/B 确认清单")
    parser.add_argument("timeline")
    parser.add_argument("--out", required=True)
    parser.add_argument("--strict", action="store_true")
    parser.add_argument(
        "--assets",
        help="定妆图所在目录，用于标注三视图/阶段图是否已生成（默认 --out）",
    )
    args = parser.parse_args(argv)

    try:
        data = load_timeline(args.timeline)
    except Exception as exc:
        print(f"读取失败：{exc}", file=sys.stderr)
        return 2
    errors = validate_timeline(data, strict=args.strict)
    if errors:
        print("时间线未通过校验，门禁清单不生成：", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    gate_a = out_dir / "gate-a.md"
    gate_b = out_dir / "gate-b.md"
    gate_a.write_text(render_gate_a(data), encoding="utf-8")
    gate_b.write_text(
        render_gate_b(data, asset_dir=args.assets or out_dir), encoding="utf-8"
    )
    print(f"已写出 {gate_a}")
    print(f"已写出 {gate_b}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
