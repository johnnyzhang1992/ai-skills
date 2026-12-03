from __future__ import annotations

import pytest

from scripts.lib import (
    ensure_dir,
    find_font,
    han_count,
    load_timeline,
    ordered_scenes,
    scene_image_name,
    scene_meta,
    stage_for_year,
)

CHARACTER = {
    "stages": [
        {"id": "youth", "year_range": [1037, 1056]},
        {"id": "middle", "year_range": [1057, 1084]},
        {"id": "late", "year_range": [1085, 1101]},
    ]
}


def test_han_count_ignores_digits_punctuation_and_spaces():
    assert han_count("03 · 元丰五年 · 1082年3月 · 黄州") == 8
    assert han_count("") == 0


def test_ordered_scenes_uses_year_month_then_id():
    data = {
        "scenes": [
            {"id": "s12", "year": 1082, "month": 7},
            {"id": "s13", "year": 1082, "month": 3},
            {"id": "s01", "year": 1037},
        ]
    }
    assert [s["id"] for s in ordered_scenes(data)] == ["s01", "s13", "s12"]


def test_ordered_scenes_sorts_monthless_after_dated_same_year():
    data = {
        "scenes": [
            {"id": "s20", "year": 1082},
            {"id": "s13", "year": 1082, "month": 3},
        ]
    }
    assert [s["id"] for s in ordered_scenes(data)] == ["s13", "s20"]


def test_ordered_scenes_breaks_month_ties_by_id():
    data = {
        "scenes": [
            {"id": "s13", "year": 1082, "month": 3},
            {"id": "s11", "year": 1082, "month": 3},
        ]
    }
    assert [s["id"] for s in ordered_scenes(data)] == ["s11", "s13"]


def test_scene_meta_with_and_without_month():
    place = {"ancient": "黄州", "modern": "湖北黄冈"}
    assert scene_meta(
        {"id": "s13", "era_year": "元丰五年", "year": 1082, "month": 3, "place": place},
        3,
    ) == "03 · 元丰五年 · 1082年3月 · 黄州"
    assert scene_meta(
        {"id": "s01", "era_year": "景祐三年", "year": 1037, "place": {"ancient": "眉山", "modern": "四川眉山"}},
        1,
    ) == "01 · 景祐三年 · 1037年 · 眉山"


def test_scene_meta_uses_first_place_from_list():
    scene = {
        "id": "s20",
        "era_year": "元丰五年",
        "year": 1082,
        "place": [
            {"ancient": "黄州赤壁", "modern": "湖北黄冈"},
            {"ancient": "临皋亭", "modern": "湖北黄冈"},
        ],
    }
    assert scene_meta(scene, 3) == "03 · 元丰五年 · 1082年 · 黄州赤壁"


def test_scene_meta_rejects_empty_place_list():
    scene = {"id": "s20", "era_year": "元丰五年", "year": 1082, "place": []}
    with pytest.raises(ValueError, match="s20"):
        scene_meta(scene, 3)


def test_scene_image_name_is_ascii_and_ordered():
    assert scene_image_name({"id": "s13"}, 3) == "03_s13.png"


def test_stage_for_year_boundaries():
    assert stage_for_year(CHARACTER, 1056)["id"] == "youth"
    assert stage_for_year(CHARACTER, 1057)["id"] == "middle"
    assert stage_for_year(CHARACTER, 1085)["id"] == "late"

    try:
        stage_for_year(CHARACTER, 1102)
    except KeyError:
        pass
    else:
        raise AssertionError("1102 应该超出所有年龄段")


def test_find_font_returns_first_existing_candidate(monkeypatch, tmp_path):
    real = tmp_path / "real.ttf"
    real.touch()
    monkeypatch.setattr("scripts.lib.font_candidates", lambda: [real])
    assert find_font() == real


def test_find_font_returns_none_when_no_candidate_exists(monkeypatch, tmp_path):
    missing = tmp_path / "missing.ttf"
    monkeypatch.setattr("scripts.lib.font_candidates", lambda: [missing])
    assert find_font() is None


def test_load_timeline_reads_yaml_object(tmp_path):
    timeline = tmp_path / "timeline.yaml"
    timeline.write_text("scenes:\n  - id: s01\n    year: 1037\n", encoding="utf-8")
    assert load_timeline(timeline)["scenes"][0]["id"] == "s01"


def test_load_timeline_missing_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_timeline(tmp_path / "nope.yaml")


def test_load_timeline_rejects_top_level_list(tmp_path):
    timeline = tmp_path / "list.yaml"
    timeline.write_text("- id: s01\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_timeline(timeline)


def test_ensure_dir_creates_nested_dirs_and_is_idempotent(tmp_path):
    target = tmp_path / "a" / "b" / "c"
    assert ensure_dir(target) == target
    assert target.is_dir()
    assert ensure_dir(target) == target
    assert target.is_dir()


def test_load_timeline_rejects_duplicate_keys(tmp_path):
    f = tmp_path / "timeline.yaml"
    f.write_text(
        "version: 1\ncharacter:\n  hair: 幅巾\n  hair: 白色包头\n", encoding="utf-8"
    )
    with pytest.raises(ValueError, match="重复字段"):
        load_timeline(f)


def test_load_timeline_accepts_unique_keys(tmp_path):
    f = tmp_path / "timeline.yaml"
    f.write_text("version: 1\npoet:\n  name: 苏轼\n  dynasty: 北宋\n", encoding="utf-8")
    assert load_timeline(f)["poet"]["name"] == "苏轼"
