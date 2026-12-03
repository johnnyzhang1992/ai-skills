from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from scripts.generate_images import (
    ProviderError,
    build_request,
    generate_from_manifest,
    normalize_image,
)


def test_normalize_rejects_4x5_because_it_cannot_clear_the_watermark(tmp_path):
    src = tmp_path / "raw.png"
    Image.new("RGB", (1024, 1280), (247, 244, 236)).save(src)
    with pytest.raises(ValueError, match="1024×1536"):
        normalize_image(src, tmp_path / "out.png")


def test_normalize_2x3_crops_watermark_band_and_keeps_subject(tmp_path):
    src = tmp_path / "raw.png"
    dst = tmp_path / "out.png"
    canvas = Image.new("RGB", (1024, 1536), (247, 244, 236))
    # 模拟右下角“Qoder AI生成”水印：底部 8%–9% 高的一条
    canvas.paste((190, 190, 190), (560, 1408, 1024, 1505))
    # 主体脚部落在裁切线以上，必须保留
    canvas.paste((20, 20, 20), (300, 1240, 460, 1330))
    canvas.save(src)
    normalize_image(src, dst)
    with Image.open(dst) as image:
        assert image.size == (1080, 1440)
        colors = image.getcolors(maxcolors=1_000_000)
    assert not any(c[1] == (190, 190, 190) for c in colors), "水印条未被裁掉"
    assert any(c[1] == (20, 20, 20) for c in colors), "主体被一起裁掉了"


def test_normalize_2x3_keeps_full_width(tmp_path):
    src = tmp_path / "raw.png"
    dst = tmp_path / "out.png"
    canvas = Image.new("RGB", (1024, 1536), (247, 244, 236))
    canvas.paste((10, 120, 200), (0, 600, 40, 900))  # 左边缘主体
    canvas.paste((200, 120, 10), (984, 600, 1024, 900))  # 右边缘主体
    canvas.save(src)
    normalize_image(src, dst)
    with Image.open(dst) as image:
        left = image.crop((0, 600, 20, 800)).getcolors(maxcolors=1000)
        right = image.crop((1060, 600, 1080, 800)).getcolors(maxcolors=1000)
    assert (10, 120, 200) in [c[1] for c in left], "左侧主体被裁掉"
    assert (200, 120, 10) in [c[1] for c in right], "右侧主体被裁掉"


def test_normalize_passes_through_final_size(tmp_path):
    src = tmp_path / "raw.png"
    dst = tmp_path / "out.png"
    Image.new("RGB", (1080, 1440), (1, 2, 3)).save(src)
    normalize_image(src, dst)
    with Image.open(dst) as image:
        assert image.size == (1080, 1440)
        assert image.getpixel((0, 0)) == (1, 2, 3)


def test_normalize_rejects_unknown_ratio(tmp_path):
    src = tmp_path / "raw.png"
    Image.new("RGB", (1000, 1000), (0, 0, 0)).save(src)
    with pytest.raises(ValueError, match="1024×1280|1080×1440"):
        normalize_image(src, tmp_path / "out.png")


def test_build_request_embeds_references_and_never_reads_key(tmp_path, monkeypatch):
    ref = tmp_path / "front.png"
    Image.new("RGB", (64, 64), (0, 0, 0)).save(ref)
    monkeypatch.setenv("IMAGE_API_KEY", "secret-value")
    request = build_request("prompt text", [ref], "test-model")
    assert request["prompt"] == "prompt text"
    assert request["size"] == "1080x1440"
    assert request["reference_images"][0]["name"] == "front.png"
    assert "secret-value" not in str(request)


def test_missing_env_raises_without_printing_secret(tmp_path, monkeypatch):
    from scripts.generate_images import post_external

    monkeypatch.delenv("IMAGE_API_BASE", raising=False)
    monkeypatch.delenv("IMAGE_API_KEY", raising=False)
    with pytest.raises(ProviderError, match="IMAGE_API_BASE"):
        post_external({"prompt": "x"})


def test_mock_generation_creates_all_outputs(tmp_path):
    manifest = {
        "scenes": [
            {"index": 1, "id": "s01", "prompt": "prompts/narrative/01_s01.md", "output": "images/01_s01.png"},
            {"index": 2, "id": "s13", "prompt": "prompts/narrative/02_s13.md", "output": "images/02_s13.png"},
        ],
        "cover": {"prompt": "prompts/cover.md", "output": "images/candidates/cover.png"},
    }
    path = tmp_path / "prompts/manifest.json"
    path.parent.mkdir(parents=True)
    import json

    path.write_text(json.dumps(manifest), encoding="utf-8")
    out = tmp_path / "build"
    paths = generate_from_manifest(path, out, provider="mock")
    assert (out / "images/01_s01.png").exists()
    assert (out / "images/02_s13.png").exists()
    assert (out / "images/candidates/cover_a.png").exists()
    assert (out / "images/candidates/cover_b.png").exists()
    assert (out / "run.yaml").exists()
    assert len(paths) == 4
