from __future__ import annotations

from pathlib import Path

import yaml

from scripts.lib import ordered_scenes
from scripts.render_prompts import (
    build_manifest,
    load_style_and_era,
    render_cover_prompt,
    render_scene_prompt,
)
from tests.factories import make_timeline


def _style_era(data):
    return load_style_and_era(data)


def test_scene_prompt_uses_stage_and_references():
    data = make_timeline()
    style, era = _style_era(data)
    scene = data["scenes"][1]
    prompt = render_scene_prompt(data, scene, 2, style, era)
    assert "文人幅巾" in prompt
    assert "月白交领长袍" in prompt
    assert "character/face/front.png" in prompt
    assert "character/narrative/middle.png" in prompt


def test_stage_boundary_uses_correct_hair():
    data = make_timeline()
    style, era = _style_era(data)
    scene = data["scenes"][0]
    scene["age"] = 12
    prompt = render_scene_prompt(data, scene, 1, style, era)
    assert "束发，无冠" in prompt
    assert "文人幅巾" not in prompt


def test_infant_scene_drops_adult_face_canon():
    data = make_timeline()
    style, era = _style_era(data)
    scene = data["scenes"][0]
    prompt = render_scene_prompt(data, scene, 1, style, era)
    assert "瘦长脸，高颧骨" not in prompt
    assert "束发" not in prompt
    assert "襁褓" in prompt
    assert "不刻画五官细节" in prompt


def test_empty_props_produce_empty_hands_and_staff_negative():
    data = make_timeline()
    style, era = _style_era(data)
    scene = data["scenes"][1]
    prompt = render_scene_prompt(data, scene, 2, style, era)
    assert "空手，双手自然垂放" in prompt
    assert "staff" in prompt.lower()
    assert "竹杖" not in prompt


def test_declared_props_are_rendered_without_staff_negative():
    data = make_timeline()
    data["scenes"][0]["props"] = ["竹杖", "芒鞋"]
    style, era = _style_era(data)
    prompt = render_scene_prompt(data, data["scenes"][0], 1, style, era)
    assert "竹杖" in prompt
    assert "空手，双手自然垂放" not in prompt
    assert "walking stick" not in prompt.lower()


def test_era_taboo_enters_negative():
    data = make_timeline()
    style, era = _style_era(data)
    prompt = render_scene_prompt(data, data["scenes"][0], 1, style, era)
    assert "左衽" in prompt
    assert "no text" in prompt.lower()


def test_cover_prompt_uses_cover_props_and_title_area():
    data = make_timeline()
    data["scenes"][1]["props"] = []
    style, era = _style_era(data)
    prompt = render_cover_prompt(data, style, era)
    assert "top-right" in prompt
    assert "竹杖" in prompt
    assert "封面标题留白" in prompt
    assert "苏轼" in prompt


def test_rendered_files_are_deterministic(tmp_path):
    from scripts.render_prompts import main

    data = make_timeline()
    source = tmp_path / "timeline.yaml"
    source.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    out1 = tmp_path / "a"
    out2 = tmp_path / "b"
    assert main([str(source), "--out", str(out1)]) == 0
    assert main([str(source), "--out", str(out2)]) == 0
    files1 = sorted(p.name for p in (out1 / "prompts/narrative").glob("*.md"))
    files2 = sorted(p.name for p in (out2 / "prompts/narrative").glob("*.md"))
    assert files1 == files2 == ["01_s01.md", "02_s12.md"]
    for name in files1:
        assert (out1 / "prompts/narrative" / name).read_bytes() == (
            out2 / "prompts/narrative" / name
        ).read_bytes()


def test_manifest_order_is_chronological():
    data = make_timeline()
    manifest = build_manifest(data)
    assert [s["id"] for s in manifest["scenes"]] == ["s01", "s12"]
    assert manifest["cover"]["title_area"] == "top-right"
    assert manifest["cover"]["props"] == ["竹杖"]


def test_costume_precedence_between_era_and_stage():
    data = make_timeline()
    style, era = _style_era(data)
    scene = data["scenes"][1]
    scene["identity"] = "official"
    prompt = render_scene_prompt(data, scene, 2, style, era)
    assert "身份服饰（仅朝会、公务场合）：圆领公服" in prompt
    assert "本图所穿（常服，优先于身份服饰）：月白交领长袍" in prompt


def test_character_block_forbids_beautified_face():
    data = make_timeline()
    style, era = _style_era(data)
    prompt = render_scene_prompt(data, data["scenes"][1], 2, style, era)
    assert "五官不做美化" in prompt
    assert "古装剧男主脸" in prompt


def test_scene_block_forbids_invented_companions():
    data = make_timeline()
    style, era = _style_era(data)
    scene = data["scenes"][1]
    scene["companions"] = []
    prompt = render_scene_prompt(data, scene, 2, style, era)
    assert "同行：无；画面中只出现主角一人，不得自行增加人物" in prompt


def test_scene_block_requires_distinct_supporting_faces():
    data = make_timeline()
    style, era = _style_era(data)
    prompt = render_scene_prompt(data, data["scenes"][1], 2, style, era)
    assert "同行：友人" in prompt
    assert "配角面貌、年龄、衣色彼此不同，不得与主角同脸" in prompt
