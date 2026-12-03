from __future__ import annotations

from scripts.validate_timeline import validate_timeline
from tests.factories import clone, make_timeline


def test_valid_timeline_has_no_errors():
    assert validate_timeline(make_timeline()) == []


def test_place_can_be_a_list_of_objects():
    data = make_timeline()
    data["scenes"][1]["place"] = [
        {"ancient": "黄州赤壁", "modern": "湖北黄冈"},
        {"ancient": "黄州", "modern": "湖北黄冈"},
    ]
    assert validate_timeline(data) == []

def test_age_must_equal_year_minus_birth_year():
    data = make_timeline()
    data["scenes"][1]["age"] = 46
    errors = validate_timeline(data)
    assert any("age" in e and "45" in e for e in errors)


def test_era_year_is_required():
    data = make_timeline()
    del data["scenes"][0]["era_year"]
    assert any("era_year" in e for e in validate_timeline(data))


def test_month_out_of_range():
    data = make_timeline()
    data["scenes"][1]["month"] = 13
    assert any("month" in e and "13" in e for e in validate_timeline(data))


def test_hand_prop_in_character_accessories_is_rejected():
    data = make_timeline()
    data["character"]["stages"][1]["accessories"] = "布履、竹杖"
    assert any("accessories" in e and "竹杖" in e for e in validate_timeline(data))


def test_long_quote_without_excerpt_marker_is_rejected():
    data = make_timeline()
    data["scenes"][1]["works"][0]["quote"] = "江" * 121
    assert any("节选" in e for e in validate_timeline(data))


def test_cover_title_line_must_fit_14_han_chars():
    data = make_timeline()
    data["cover"]["title_line"] = "大" * 15
    assert any("title_line" in e for e in validate_timeline(data))


def test_composite_requires_two_to_three_events_and_disclaimer():
    data = make_timeline()
    data["scenes"][0]["type"] = "composite"
    errors = validate_timeline(data)
    assert any("composite" in e and "events" in e for e in errors)
    assert any("disclaimer" in e for e in errors)


def test_high_confidence_rejects_tier_d_reference():
    data = make_timeline()
    data["character"]["portrait_confidence"] = "high"
    data["character"]["portrait_refs"] = [{"title": "网图", "tier": "D", "note": ""}]
    assert any("非 D 级参考" in e for e in validate_timeline(data))


def test_stage_ranges_must_cover_all_scene_years():
    data = make_timeline()
    data["character"]["stages"][2]["year_range"] = [1085, 1100]
    data["scenes"][1]["year"] = 1101
    data["scenes"][1]["age"] = 64
    assert any("1101" in e for e in validate_timeline(data))


def test_strict_requires_at_least_eight_narrative_scenes():
    data = make_timeline()
    assert validate_timeline(data) == []
    assert any("至少 8" in e for e in validate_timeline(data, strict=True))


def test_cli_prints_specific_error(tmp_path, capsys):
    import yaml
    from scripts.validate_timeline import main

    data = make_timeline()
    data["scenes"][0]["age"] = 99
    path = tmp_path / "timeline.yaml"
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")

    assert main([str(path)]) == 1
    out = capsys.readouterr().out
    assert "scenes[0].age" in out
    assert "99" in out


def test_cli_reports_invalid_yaml_without_traceback(tmp_path, capsys):
    from scripts.validate_timeline import main

    path = tmp_path / "broken.yaml"
    path.write_text("scenes: [unclosed", encoding="utf-8")

    assert main([str(path)]) == 2
    out = capsys.readouterr().out
    assert out.startswith("ERROR:")


def test_string_scene_year_returns_error_not_exception():
    data = make_timeline()
    data["scenes"][1]["year"] = "1082"
    errors = validate_timeline(data)
    assert isinstance(errors, list)
    assert any("scenes[1].year" in e for e in errors)


def test_null_scene_year_returns_error_not_exception():
    data = make_timeline()
    data["scenes"][1]["year"] = None
    errors = validate_timeline(data)
    assert isinstance(errors, list)
    assert any("scenes[1].year" in e for e in errors)


def test_non_object_scene_returns_error_not_exception():
    data = make_timeline()
    data["scenes"] = ["oops"]
    errors = validate_timeline(data)
    assert isinstance(errors, list)
    assert any("scenes[0]" in e for e in errors)


def test_non_object_stage_returns_error_not_exception():
    data = make_timeline()
    data["character"]["stages"] = ["oops"]
    errors = validate_timeline(data)
    assert isinstance(errors, list)
    assert any("character.stages[0]" in e for e in errors)


def test_year_approx_requires_about_marker_in_copy():
    data = make_timeline()
    data["scenes"][0]["year_approx"] = True
    errors = validate_timeline(data)
    assert any("scenes[0].copy" in e and "year_approx" in e for e in errors)


def test_year_approx_accepts_about_marker():
    data = make_timeline()
    data["scenes"][0]["year_approx"] = True
    data["scenes"][0]["copy"]["body"] = "约" + data["scenes"][0]["copy"]["body"]
    assert validate_timeline(data) == []


def test_scene_title_is_required():
    data = make_timeline()
    del data["scenes"][0]["title"]
    assert any("scenes[0].title" in e for e in validate_timeline(data))


def test_mangxie_accessory_is_rejected():
    data = make_timeline()
    data["character"]["stages"][1]["accessories"] = "布履、芒鞋"
    errors = validate_timeline(data)
    assert any("accessories" in e and "芒鞋" in e for e in errors)


def test_exact_umbrella_part_is_rejected():
    for accessory in ("布履、伞", "布履、油纸伞"):
        data = make_timeline()
        data["character"]["stages"][1]["accessories"] = accessory
        assert any("accessories" in e for e in validate_timeline(data))


def test_umbrella_canopy_accessory_is_not_rejected():
    data = make_timeline()
    data["character"]["stages"][1]["accessories"] = "布履、伞盖"
    assert validate_timeline(data) == []


def test_more_than_19_scenes_only_reports_upper_bound():
    data = make_timeline()
    template = data["scenes"][1]
    for i in range(25 - len(data["scenes"])):
        scene = clone(template)
        scene["id"] = f"x{i:02d}"
        data["scenes"].append(scene)
    errors = validate_timeline(data, strict=True)
    assert any("最多 19" in e for e in errors)
    assert not any("至少 8" in e for e in errors)


def test_source_without_id_cannot_satisfy_evidence():
    data = make_timeline()
    data["sources"][0]["id"] = ""
    data["scenes"][0]["evidence"] = [""]
    errors = validate_timeline(data)
    assert any("sources[0].id" in e for e in errors)
    assert any("scenes[0].evidence" in e for e in errors)


def test_empty_place_list_is_rejected():
    data = make_timeline()
    data["scenes"][1]["place"] = []
    assert any("scenes[1].place" in e for e in validate_timeline(data))


def test_scalar_place_is_rejected():
    data = make_timeline()
    data["scenes"][1]["place"] = "眉山"
    assert any("scenes[1].place" in e for e in validate_timeline(data))


def test_evidence_elements_must_be_strings():
    data = make_timeline()
    data["scenes"][0]["evidence"] = [{}]
    errors = validate_timeline(data)
    assert any("evidence" in e and "字符串" in e for e in errors)


def test_props_must_not_conflict_with_composition():
    data = make_timeline()
    data["scenes"][1]["composition"] = "雨中山道，无伞无蓑衣"
    data["scenes"][1]["props"] = ["竹杖", "雨伞"]
    errors = validate_timeline(data)
    assert any("composition" in e and "雨伞" in e for e in errors)


def test_imagery_props_without_negative_composition_are_allowed():
    data = make_timeline()
    data["scenes"][1]["composition"] = "雨中山道，竹杖点地"
    data["scenes"][1]["props"] = ["竹杖", "蓑衣"]
    assert validate_timeline(data) == []
