from __future__ import annotations

from pathlib import Path

import yaml

from scripts.compose_article import compose
from scripts.compose_cover import compose_cover
from scripts.generate_images import generate_from_manifest
from scripts.render_prompts import main as render_main
from scripts.validate_timeline import validate_timeline

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/su-shi/timeline.yaml"


def test_example_validates_and_runs_offline(tmp_path):
    data = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))
    assert validate_timeline(data) == []

    build = tmp_path / "build"
    assert render_main([str(EXAMPLE), "--out", str(build)]) == 0
    manifest = build / "prompts/manifest.json"
    assert manifest.exists()

    generate_from_manifest(manifest, build, provider="mock")
    cover_bg = build / "images/candidates/cover_a.png"
    assert cover_bg.exists()
    assert not (build / "images/00_cover.png").exists()

    compose_cover(cover_bg, data, build / "images/00_cover.png")
    paths = compose(data, build / "images", build)
    article = paths["article"].read_text(encoding="utf-8")
    assert "沙湖道中遇雨" in article
    assert "竹杖芒鞋轻胜马" in article
    assert "元丰五年 · 1082年3月 · 黄州" in article
    assert "{{" not in paths["preview"].read_text(encoding="utf-8")
    assert "{{" not in paths["wechat"].read_text(encoding="utf-8")
