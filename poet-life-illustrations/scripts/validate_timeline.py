from __future__ import annotations

import argparse
import json
import re
import sys
from typing import Any

import yaml

from scripts.lib import han_count, load_timeline

TYPES = {"fact", "composite", "artistic"}
IDENTITIES = {"commoner", "scholar", "official", "exile", "recluse"}
MOTIONS = {"push_in", "pan_left", "pan_right", "static"}
SCALES = {"far", "mid", "close"}
TITLE_AREAS = {"top-left", "top-right", "bottom-left", "bottom-right"}
TIERS = {"A", "B", "C", "D"}
HAND_PROP_TOKENS = ("竹杖", "藤杖", "手杖", "雨伞", "酒器", "书卷", "羽扇", "芒鞋")
HAND_PROP_PARTS = {"伞", "油纸伞"}
HAND_PROP_SPLIT = re.compile(r"[、，,\s]+")


def _stage_covers(stage: Any, year: int) -> bool:
    if not isinstance(stage, dict):
        return False
    year_range = stage.get("year_range")
    if not isinstance(year_range, list) or len(year_range) != 2:
        return False
    if not all(isinstance(v, int) and not isinstance(v, bool) for v in year_range):
        return False
    return year_range[0] <= year <= year_range[1]


def _obj(value: Any, path: str, errors: list[str]) -> dict[str, Any]:
    if not isinstance(value, dict):
        errors.append(f"{path}: 必须是对象，实际为 {type(value).__name__}")
        return {}
    return value


def _text(
    obj: dict[str, Any], key: str, path: str, errors: list[str], *, required: bool = True
) -> str:
    if key not in obj:
        if required:
            errors.append(f"{path}.{key}: 缺少字段")
        return ""
    value = obj[key]
    if not isinstance(value, str) or not value.strip():
        errors.append(f"{path}.{key}: 必须是非空字符串，实际为 {value!r}")
        return ""
    return value.strip()


def _plain_str(obj: dict[str, Any], key: str, path: str, errors: list[str]) -> str:
    value = obj.get(key, "")
    if not isinstance(value, str):
        errors.append(f"{path}.{key}: 必须是字符串，实际为 {value!r}")
        return ""
    return value.strip()


def _int(
    obj: dict[str, Any],
    key: str,
    path: str,
    errors: list[str],
    *,
    required: bool = True,
    lo: int | None = None,
    hi: int | None = None,
) -> int | None:
    if key not in obj or obj[key] is None:
        if required:
            errors.append(f"{path}.{key}: 缺少字段")
        return None
    value = obj[key]
    if isinstance(value, bool) or not isinstance(value, int):
        errors.append(f"{path}.{key}: 必须是整数，实际为 {value!r}")
        return None
    if lo is not None and value < lo:
        errors.append(f"{path}.{key}: 不能小于 {lo}，实际为 {value}")
    if hi is not None and value > hi:
        errors.append(f"{path}.{key}: 不能大于 {hi}，实际为 {value}")
    return value


def _list(obj: dict[str, Any], key: str, path: str, errors: list[str], *, required: bool = True) -> list:
    if key not in obj:
        if required:
            errors.append(f"{path}.{key}: 缺少字段")
        return []
    value = obj[key]
    if not isinstance(value, list):
        errors.append(f"{path}.{key}: 必须是数组，实际为 {type(value).__name__}")
        return []
    return value


def validate_timeline(data: dict[str, Any], *, strict: bool = False) -> list[str]:
    errors: list[str] = []

    if not isinstance(data, dict):
        return ["timeline: 顶层必须是对象"]
    if data.get("version") != 1:
        errors.append(f"version: 必须是 1，实际为 {data.get('version')!r}")

    poet = _obj(data.get("poet"), "poet", errors)
    _text(poet, "name", "poet", errors)
    _text(poet, "slug", "poet", errors)
    _text(poet, "dynasty", "poet", errors)
    gender = _text(poet, "gender", "poet", errors)
    if gender and gender not in {"male", "female"}:
        errors.append(f"poet.gender: 必须是 male 或 female，实际为 {gender!r}")
    birth_year = _int(poet, "birth_year", "poet", errors)
    death_year = _int(poet, "death_year", "poet", errors)
    if birth_year is not None and death_year is not None and birth_year >= death_year:
        errors.append(f"poet: birth_year({birth_year}) 必须小于 death_year({death_year})")
    birth_place = _obj(poet.get("birth_place"), "poet.birth_place", errors)
    _text(birth_place, "ancient", "poet.birth_place", errors)
    _text(birth_place, "modern", "poet.birth_place", errors)

    source_ids: set[str] = set()
    sources = data.get("sources")
    if not isinstance(sources, list) or not sources:
        errors.append("sources: 至少需要一条来源")
    else:
        for i, raw in enumerate(sources):
            path = f"sources[{i}]"
            source = _obj(raw, path, errors)
            sid = _text(source, "id", path, errors)
            _text(source, "title", path, errors)
            if sid and sid in source_ids:
                errors.append(f"{path}.id: 重复的来源 id {sid!r}")
            if sid:
                source_ids.add(sid)

    era = _obj(data.get("era"), "era", errors)
    _text(era, "ref", "era", errors)

    chapters = data.get("chapters")
    chapter_ids: set[int] = set()
    if not isinstance(chapters, list):
        errors.append("chapters: 必须是数组")
    elif len(chapters) != 4:
        errors.append(f"chapters: 必须恰好 4 章，实际为 {len(chapters)}")
    else:
        for i, raw in enumerate(chapters):
            path = f"chapters[{i}]"
            chapter = _obj(raw, path, errors)
            cid = _int(chapter, "id", path, errors, lo=1, hi=4)
            if cid is not None:
                if cid in chapter_ids:
                    errors.append(f"{path}.id: 重复的章节 id {cid}")
                chapter_ids.add(cid)
            title = _text(chapter, "title", path, errors)
            if title and not 2 <= han_count(title) <= 8:
                errors.append(f"{path}.title: 需 2–8 个汉字，实际 {han_count(title)} 个：{title!r}")
            summary = _text(chapter, "summary", path, errors)
            if summary and not 8 <= han_count(summary) <= 30:
                errors.append(f"{path}.summary: 需 8–30 个汉字，实际 {han_count(summary)} 个")
            breather = _plain_str(chapter, "breather", path, errors)
            if breather and han_count(breather) > 40:
                errors.append(f"{path}.breather: 不能超过 40 个汉字，实际 {han_count(breather)} 个")
        if chapter_ids != {1, 2, 3, 4}:
            errors.append(f"chapters: id 必须覆盖 1–4，实际为 {sorted(chapter_ids)}")

    character = _obj(data.get("character"), "character", errors)
    confidence = _text(character, "portrait_confidence", "character", errors)
    if confidence and confidence not in {"high", "medium", "low"}:
        errors.append(
            f"character.portrait_confidence: 必须是 high/medium/low，实际为 {confidence!r}"
        )
    refs = _list(character, "portrait_refs", "character", errors, required=False)
    valid_refs = 0
    for i, raw in enumerate(refs):
        path = f"character.portrait_refs[{i}]"
        ref = _obj(raw, path, errors)
        _text(ref, "title", path, errors)
        tier = _text(ref, "tier", path, errors)
        if tier and tier not in TIERS:
            errors.append(f"{path}.tier: 必须是 A/B/C/D，实际为 {tier!r}")
        if tier and tier != "D":
            valid_refs += 1
    likeness = _obj(character.get("likeness"), "character.likeness", errors)
    attested = _list(likeness, "attested", "character.likeness", errors, required=False)
    _list(likeness, "inferred", "character.likeness", errors, required=False)
    if confidence in {"high", "medium"}:
        if valid_refs == 0:
            errors.append("character.portrait_refs: high/medium 至少需要一条非 D 级参考")
        if len(attested) < 2:
            errors.append("character.likeness.attested: high/medium 至少需要 2 项")

    face_canon = _obj(character.get("face_canon"), "character.face_canon", errors)
    for key in ("front", "three_quarter", "profile"):
        _text(face_canon, key, "character.face_canon", errors)

    face = _obj(character.get("face"), "character.face", errors)
    for key in ("shape", "eyes", "nose", "mouth", "hairline", "beard", "marks"):
        _text(face, key, "character.face", errors)
    _list(character, "constants", "character", errors, required=False)

    stages = character.get("stages")
    if not isinstance(stages, list) or not stages:
        errors.append("character.stages: 至少需要 1 个阶段")
        stages = []
    for i, raw in enumerate(stages):
        path = f"character.stages[{i}]"
        stage = _obj(raw, path, errors)
        _text(stage, "id", path, errors)
        year_range = _list(stage, "year_range", path, errors)
        if len(year_range) != 2:
            errors.append(f"{path}.year_range: 必须是 [start, end]，实际为 {year_range!r}")
        else:
            start, end = year_range
            if not all(isinstance(v, int) and not isinstance(v, bool) for v in year_range):
                errors.append(f"{path}.year_range: 必须是两个整数，实际为 {year_range!r}")
            elif start > end:
                errors.append(f"{path}.year_range: 起点 {start} 大于终点 {end}")
        for key in ("face", "hair", "beard", "robe", "reference"):
            _text(stage, key, path, errors)
        accessories = stage.get("accessories", "")
        if isinstance(accessories, list):
            accessories = "、".join(str(v) for v in accessories)
        if not isinstance(accessories, str):
            errors.append(f"{path}.accessories: 必须是字符串或数组，实际为 {type(accessories).__name__}")
            accessories = ""
        for token in HAND_PROP_TOKENS:
            if token in accessories:
                errors.append(
                    f"{path}.accessories: 手持物 {token!r} 不能写进角色常服；请放到 scene.props"
                )
        for part in HAND_PROP_SPLIT.split(accessories):
            if part in HAND_PROP_PARTS:
                errors.append(
                    f"{path}.accessories: 手持物 {part!r} 不能写进角色常服；请放到 scene.props"
                )

    scenes = data.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        errors.append("scenes: 至少需要 1 个场景")
        scenes = []
    if len(scenes) > 19:
        errors.append(f"scenes: 叙事图最多 19 张，实际为 {len(scenes)}")
    if strict and len(scenes) < 8:
        errors.append(f"scenes: 完整运行需至少 8 张叙事图，实际为 {len(scenes)}")

    scene_ids: set[str] = set()
    scene_years: list[int] = []
    for i, raw in enumerate(scenes):
        path = f"scenes[{i}]"
        scene = _obj(raw, path, errors)
        sid = _text(scene, "id", path, errors)
        if sid and sid in scene_ids:
            errors.append(f"{path}.id: 重复的场景 id {sid!r}")
        scene_ids.add(sid)
        _text(scene, "title", path, errors)

        chapter = _int(scene, "chapter", path, errors)
        if chapter is not None and chapter not in {1, 2, 3, 4}:
            errors.append(f"{path}.chapter: 必须引用 1–4 章，实际为 {chapter}")

        year = _int(scene, "year", path, errors)
        if year is not None:
            scene_years.append(year)
        _text(scene, "era_year", path, errors)
        if "month" in scene and scene["month"] is not None:
            _int(scene, "month", path, errors, lo=1, hi=12)
        age = _int(scene, "age", path, errors)
        if age is not None and year is not None and birth_year is not None and age != year - birth_year:
            errors.append(
                f"{path}.age: 必须等于 year - birth_year = {year - birth_year}，实际为 {age}"
            )

        scene_type = _text(scene, "type", path, errors)
        if scene_type and scene_type not in TYPES:
            errors.append(f"{path}.type: 必须是 fact/composite/artistic，实际为 {scene_type!r}")
        identity = _text(scene, "identity", path, errors)
        if identity and identity not in IDENTITIES:
            errors.append(f"{path}.identity: 非法身份 {identity!r}")

        events = _list(scene, "events", path, errors)
        if not events:
            errors.append(f"{path}.events: 至少需要 1 个事件")
        place_raw = scene.get("place")
        places = place_raw if isinstance(place_raw, list) else [place_raw]
        if not isinstance(place_raw, (dict, list)) or not places:
            errors.append(f"{path}.place: 必须是对象或非空对象列表，实际为 {place_raw!r}")
        else:
            for j, raw_place in enumerate(places):
                ppath = f"{path}.place[{j}]" if isinstance(place_raw, list) else f"{path}.place"
                place = _obj(raw_place, ppath, errors)
                _text(place, "ancient", ppath, errors)
                _text(place, "modern", ppath, errors)
        _list(scene, "companions", path, errors, required=False)
        props = _list(scene, "props", path, errors, required=False)
        for j, prop in enumerate(props):
            if not isinstance(prop, str) or not prop.strip():
                errors.append(f"{path}.props[{j}]: 必须是非空字符串，实际为 {prop!r}")

        composition_text = scene.get("composition")
        composition_text = composition_text if isinstance(composition_text, str) else ""
        prop_text = "、".join(p for p in props if isinstance(p, str))
        for negative, token in (
            ("无伞", "伞"),
            ("没有伞", "伞"),
            ("无雨具", "伞"),
            ("无蓑衣", "蓑衣"),
            ("雨具已先行", "伞"),
            ("雨具已先行", "蓑衣"),
        ):
            if negative in composition_text and token in prop_text:
                matched = next(
                    (p for p in props if isinstance(p, str) and token in p), token
                )
                errors.append(
                    f"{path}.props: composition 写了“{negative}”，props 不能含 {matched}"
                )

        evidence = _list(scene, "evidence", path, errors, required=False)
        for ev in evidence:
            if not isinstance(ev, str):
                errors.append(f"{path}.evidence: 来源 id 必须是字符串，实际为 {ev!r}")
            elif ev not in source_ids:
                errors.append(f"{path}.evidence: 引用了不存在的来源 id {ev!r}")
        if scene_type in {"fact", "composite"} and not evidence:
            errors.append(f"{path}.evidence: fact/composite 至少需要一条来源")

        copy = _obj(scene.get("copy"), f"{path}.copy", errors)
        heading = _text(copy, "heading", f"{path}.copy", errors)
        if heading and not 4 <= han_count(heading) <= 8:
            errors.append(f"{path}.copy.heading: 需 4–8 个汉字，实际 {han_count(heading)} 个")
        body = _text(copy, "body", f"{path}.copy", errors)
        if body and not 60 <= han_count(body) <= 120:
            errors.append(f"{path}.copy.body: 需 60–120 个汉字，实际 {han_count(body)} 个")
        disclaimer = _plain_str(copy, "disclaimer", f"{path}.copy", errors)
        if scene_type == "composite":
            if not 2 <= len(events) <= 3:
                errors.append(f"{path}.events: composite 需 2–3 个事件，实际为 {len(events)}")
            if not disclaimer:
                errors.append(f"{path}.copy.disclaimer: composite 必须有演绎声明")
        if scene_type == "artistic" and not disclaimer:
            errors.append(f"{path}.copy.disclaimer: artistic 必须有演绎声明")
        if scene.get("year_approx") is True and "约" not in f"{heading}{body}":
            errors.append(f"{path}.copy: year_approx=true 时文案需写“约”")

        works = _list(scene, "works", path, errors, required=False)
        for j, raw_work in enumerate(works):
            wpath = f"{path}.works[{j}]"
            work = _obj(raw_work, wpath, errors)
            _text(work, "title", wpath, errors)
            quote = _text(work, "quote", wpath, errors)
            source = _text(work, "source", wpath, errors)
            if source and source not in source_ids:
                errors.append(f"{wpath}.source: 引用了不存在的来源 id {source!r}")
            if quote and han_count(quote) > 120 and "节选" not in quote:
                errors.append(f"{wpath}.quote: 超过 120 个汉字但未标“节选”")

        _text(scene, "composition", path, errors)
        _text(scene, "mood", path, errors)
        scale = scene.get("scale")
        if scale is not None and scale not in SCALES:
            errors.append(f"{path}.scale: 必须是 far/mid/close，实际为 {scale!r}")
        motion = _text(scene, "motion", path, errors)
        if motion and motion not in MOTIONS:
            errors.append(f"{path}.motion: 必须是 push_in/pan_left/pan_right/static，实际为 {motion!r}")
        for key in ("disputed", "year_approx"):
            if key in scene and not isinstance(scene[key], bool):
                errors.append(f"{path}.{key}: 必须是布尔值，实际为 {scene[key]!r}")

    for year in scene_years:
        if not any(_stage_covers(s, year) for s in stages):
            errors.append(f"character.stages: 未覆盖场景年份 {year}")

    cover = _obj(data.get("cover"), "cover", errors)
    cover_scene_id = _text(cover, "scene_id", "cover", errors)
    if cover_scene_id and cover_scene_id not in scene_ids:
        errors.append(f"cover.scene_id: 场景 {cover_scene_id!r} 不存在")
    title_name = _text(cover, "title_name", "cover", errors)
    if title_name and not 2 <= han_count(title_name) <= 4:
        errors.append(f"cover.title_name: 需 2–4 个汉字，实际 {han_count(title_name)} 个")
    title_line = _text(cover, "title_line", "cover", errors)
    if title_line and han_count(title_line) > 14:
        errors.append(f"cover.title_line: 不能超过 14 个汉字，实际 {han_count(title_line)} 个")
    _text(cover, "title_source", "cover", errors)
    area = _text(cover, "title_area", "cover", errors)
    if area and area not in TITLE_AREAS:
        errors.append(f"cover.title_area: 非法区域 {area!r}")
    if "seal" in cover and not isinstance(cover["seal"], bool):
        errors.append(f"cover.seal: 必须是布尔值，实际为 {cover['seal']!r}")
    _list(cover, "props", "cover", errors, required=False)

    cover_scene = None
    if cover_scene_id:
        cover_scene = next(
            (s for s in scenes if isinstance(s, dict) and s.get("id") == cover_scene_id),
            None,
        )
    if cover_scene is not None:
        cover_year = cover_scene.get("year")
        if isinstance(cover_year, int) and not isinstance(cover_year, bool):
            cover_stage = next(
                (s for s in stages if _stage_covers(s, cover_year)),
                None,
            )
            if cover_stage is None:
                errors.append("cover.scene_id: 对应年份没有匹配的角色阶段")
            elif not cover_stage.get("cover_reference"):
                errors.append("character.stages: 封面场景对应阶段缺少 cover_reference")

    article = data.get("article")
    if article is not None:
        article = _obj(article, "article", errors)
        _text(article, "title", "article", errors)
        intro = _text(article, "intro", "article", errors)
        ending = _text(article, "ending", "article", errors)
        if intro and not 80 <= han_count(intro) <= 150:
            errors.append(f"article.intro: 需 80–150 个汉字，实际 {han_count(intro)} 个")
        if ending and not 80 <= han_count(ending) <= 150:
            errors.append(f"article.ending: 需 80–150 个汉字，实际 {han_count(ending)} 个")

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="校验 timeline.yaml")
    parser.add_argument("timeline", help="timeline.yaml 路径")
    parser.add_argument("--strict", action="store_true", help="完整运行时检查 8–19 张叙事图")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args(argv)

    try:
        data = load_timeline(args.timeline)
    except (FileNotFoundError, ValueError, yaml.YAMLError) as exc:
        print(f"ERROR: {exc}")
        return 2

    errors = validate_timeline(data, strict=args.strict)
    if args.json:
        print(json.dumps({"ok": not errors, "errors": errors}, ensure_ascii=False, indent=2))
    else:
        if errors:
            print(f"timeline 校验失败：{len(errors)} 个问题")
            for error in errors:
                print(f"- {error}")
        else:
            print("timeline 校验通过")
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
