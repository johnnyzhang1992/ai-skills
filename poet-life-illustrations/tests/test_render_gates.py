from __future__ import annotations

from pathlib import Path

import yaml

from scripts.render_gates import main, render_gate_a, render_gate_b
from tests.factories import make_timeline


def write_timeline(tmp_path: Path, data: dict) -> Path:
    path = tmp_path / "timeline.yaml"
    path.write_text(
        yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    return path


def test_gate_a_covers_every_scene_with_meta_evidence_and_copy():
    data = make_timeline()
    text = render_gate_a(data)
    assert "门禁 A" in text
    assert "苏轼" in text and "北宋" in text
    assert "共 2 场" in text
    assert "s01" in text and "s12" in text
    assert "景祐三年 · 1037年" in text
    assert "元丰五年 · 1082年7月" in text
    assert "依据：S1" in text
    assert "依据：S2、S3" in text
    assert "眉山有子" in text and "大江东去" in text
    assert "《定风波·莫听穿林打叶声》" in text
    assert "竹杖芒鞋轻胜马" in text
    assert "苏轼：一蓑烟雨任平生" in text
    assert "大江东去，浪淘尽，千古风流人物" in text
    assert "确认清单" in text


def test_gate_a_marks_scene_without_hand_props():
    text = render_gate_a(make_timeline())
    assert text.count("手持道具：空手") == 2


def test_gate_a_labels_quotes_as_full_or_excerpt():
    data = make_timeline()
    text = render_gate_a(data)
    assert "《念奴娇·赤壁怀古》（全文）" in text
    data["scenes"][1]["works"][0]["quote"] = "大江东去，" * 40
    text = render_gate_a(data)
    assert "《念奴娇·赤壁怀古》（节选）" in text


def test_gate_a_flags_disputed_and_approximate_years():
    data = make_timeline()
    data["scenes"][1]["disputed"] = True
    data["scenes"][1]["year_approx"] = True
    text = render_gate_a(data)
    assert "- 标注：存疑；年份为约计" in text


def test_gate_b_records_canon_stages_and_cover_composition():
    text = render_gate_b(make_timeline())
    assert "character/narrative/youth.png" in text
    assert "门禁 B" in text
    assert "medium" in text
    assert "传世苏轼画像（后世摹绘）" in text
    assert "清瘦长脸" in text
    assert "眼型" in text
    assert "瘦长脸，高颧骨" in text
    assert "youth" in text and "middle" in text and "late" in text
    assert "1057–1084" in text
    assert "character/cover/middle.png" in text
    assert "江面开阔" in text
    assert "不批量出图" in text


def test_gate_b_reports_missing_and_present_face_assets(tmp_path):
    data = make_timeline()
    text = render_gate_b(data, asset_dir=tmp_path)
    assert "缺失" in text
    assert "character/narrative/youth.png　缺失" in text
    assert "character/cover/middle.png　缺失" in text

    face = tmp_path / "character" / "face"
    face.mkdir(parents=True)
    (face / "front.png").write_bytes(b"x")
    text = render_gate_b(data, asset_dir=tmp_path)
    assert "character/face/front.png　已生成" in text
    assert "character/face/profile.png　缺失" in text


def test_main_writes_both_gate_files(tmp_path):
    path = write_timeline(tmp_path, make_timeline())
    out = tmp_path / "build"
    code = main([str(path), "--out", str(out)])
    assert code == 0
    gate_a = (out / "gate-a.md").read_text(encoding="utf-8")
    gate_b = (out / "gate-b.md").read_text(encoding="utf-8")
    assert "s12" in gate_a
    assert "face_canon" in gate_b


def test_main_refuses_invalid_timeline(tmp_path):
    data = make_timeline()
    data["scenes"][0]["copy"]["body"] = "太短"
    path = write_timeline(tmp_path, data)
    out = tmp_path / "build"
    code = main([str(path), "--out", str(out)])
    assert code == 1
    assert not (out / "gate-a.md").exists()
