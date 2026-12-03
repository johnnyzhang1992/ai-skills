from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from PIL import Image

from scripts.compose_article import compose
from scripts.lib import ordered_scenes
from tests.factories import ENDING, FOOTER_NOTE, INTRO, SECOND_WORK, make_timeline

PAPER = (247, 244, 236)


def _prepare(tmp_path: Path, data: dict) -> tuple[Path, Path]:
    out = tmp_path / "out"
    image_dir = out / "images"
    image_dir.mkdir(parents=True)
    Image.new("RGB", (1080, 1440), PAPER).save(image_dir / "00_cover.png")
    for index, scene in enumerate(ordered_scenes(data), start=1):
        Image.new("RGB", (1080, 1440), PAPER).save(
            image_dir / f"{index:02d}_{scene['id']}.png"
        )
    return image_dir, out


def _run_cli(*args: str):
    import subprocess
    import sys

    return subprocess.run(
        [sys.executable, "-m", "scripts.compose_article", *args],
        capture_output=True,
        text=True,
        cwd=Path(__file__).resolve().parents[1],
    )


def test_compose_writes_markdown_and_html(tmp_path):
    data = make_timeline()
    image_dir, out = _prepare(tmp_path, data)
    paths = compose(data, image_dir, out)
    assert set(paths) == {"article", "preview", "wechat", "cards"}
    article = paths["article"].read_text(encoding="utf-8")
    assert "# 苏轼：一蓑烟雨任平生" in article
    assert "## 第一章 出身与少年" in article
    assert "01 · 景祐三年 · 1037年 · 眉州眉山" in article
    assert "02 · 元丰五年 · 1082年7月 · 黄州赤壁" in article
    assert "images/00_cover.png" in article
    assert "images/01_s01.png" in article
    assert "images/02_s12.png" in article
    assert "人生如逆旅，我亦是行人。" in article
    assert "大江东去，浪淘尽，千古风流人物。" in article
    assert SECOND_WORK["quote"] in article
    assert "参考来源" in article
    assert FOOTER_NOTE in article
    assert article.index(FOOTER_NOTE) < article.index("参考来源") < article.index("形象参考")
    assert "形象参考：形象参考" not in article

    preview = paths["preview"].read_text(encoding="utf-8")
    assert "grid-template-columns:repeat(12,1fr)" in preview
    assert "aspect-ratio:3/4" in preview
    assert "aspect-ratio:2.6/1" in preview
    assert "object-position:center 22%" in preview
    assert "images/00_cover.png" in preview
    assert '<figure class="chapter-hero"><img src="images/01_s01.png"' in preview
    assert INTRO in preview
    assert ENDING in preview
    assert "人生如逆旅，我亦是行人。" in preview
    assert "大江东去，浪淘尽，千古风流人物。" in preview
    assert SECOND_WORK["quote"] in preview
    assert "{{" not in preview
    assert "形象参考：形象参考" not in preview

    wechat = paths["wechat"].read_text(encoding="utf-8")
    assert "display:flex" not in wechat
    assert "position:absolute" not in wechat
    assert "grid-template" not in wechat
    assert "<style" not in wechat
    assert "width:100%" in wechat
    assert "images/00_cover.png" in wechat
    assert "人生如逆旅，我亦是行人。" in wechat
    assert "大江东去，浪淘尽，千古风流人物。" in wechat
    assert SECOND_WORK["quote"] in wechat
    assert "图片需先上传公众号素材库，再将 images/… 替换为素材地址" in wechat
    assert "padding-top:14px" in wechat
    assert "margin-top:16px" in wechat
    assert ">第一章<" in wechat
    assert "font-size:30px" in wechat
    assert FOOTER_NOTE in wechat
    assert wechat.index("北归途中") < wechat.index("参考来源") < wechat.index("形象参考")
    assert "形象参考：形象参考" not in wechat

    cards = paths["cards"].read_text(encoding="utf-8")
    assert "page-break-after:always" in cards
    assert "images/00_cover.png" in cards
    assert "images/01_s01.png" in cards
    assert "景祐三年 · 1037年 · 眉州眉山" in cards
    assert SECOND_WORK["quote"] in cards
    assert "形象参考：形象参考" not in cards
    assert "{{" not in cards


def test_missing_image_raises_with_path(tmp_path):
    data = make_timeline()
    image_dir = tmp_path / "out" / "images"
    image_dir.mkdir(parents=True)
    with pytest.raises(FileNotFoundError) as exc:
        compose(data, image_dir, tmp_path / "out")
    assert "00_cover.png" in str(exc.value)


def test_wrong_image_size_raises(tmp_path):
    data = make_timeline()
    image_dir, out = _prepare(tmp_path, data)
    Image.new("RGB", (100, 100), (0, 0, 0)).save(image_dir / "00_cover.png")
    with pytest.raises(ValueError) as exc:
        compose(data, image_dir, out)
    assert "1080×1440" in str(exc.value) or "1080x1440" in str(exc.value)


def test_invalid_timeline_is_rejected_before_writing(tmp_path):
    data = make_timeline()
    data["version"] = 2
    out = tmp_path / "out"
    with pytest.raises(ValueError, match="校验失败"):
        compose(data, tmp_path / "images", out)
    assert not out.exists()


def test_images_must_equal_out_images(tmp_path):
    data = make_timeline()
    with pytest.raises(ValueError) as exc:
        compose(data, tmp_path / "images", tmp_path / "out")
    message = str(exc.value)
    assert str((tmp_path / "images").resolve()) in message
    assert str((tmp_path / "out" / "images").resolve()) in message


@pytest.mark.parametrize("prefix", ["形象参考：", "形象参考:", "形象参考"])
def test_portrait_label_is_not_duplicated(tmp_path, prefix):
    data = make_timeline()
    data["article"]["portrait_note"] = prefix + "《扶杖醉坐图》等后世画像；形象为艺术塑造。"
    image_dir, out = _prepare(tmp_path, data)
    paths = compose(data, image_dir, out)
    for name in ("article", "preview", "wechat"):
        text = paths[name].read_text(encoding="utf-8")
        assert "形象参考：形象参考" not in text
        assert "形象参考：《扶杖醉坐图》" in text


def test_wechat_renders_every_work(tmp_path):
    data = make_timeline()
    image_dir, out = _prepare(tmp_path, data)
    wechat = compose(data, image_dir, out)["wechat"].read_text(encoding="utf-8")
    assert wechat.count("<blockquote") == 2
    assert "《念奴娇·赤壁怀古》" in wechat
    assert "大江东去，浪淘尽，千古风流人物。" in wechat
    assert SECOND_WORK["title"] in wechat
    assert SECOND_WORK["quote"] in wechat


def test_preview_chapter_opener_image(tmp_path):
    data = make_timeline()
    image_dir, out = _prepare(tmp_path / "default", data)
    preview = compose(data, image_dir, out)["preview"].read_text(encoding="utf-8")
    assert '<figure class="chapter-hero"><img src="images/01_s01.png"' in preview

    explicit = make_timeline()
    explicit["chapters"][0]["image"] = "chapter-openers/ch01.png"
    image_dir, out = _prepare(tmp_path / "explicit", explicit)
    preview = compose(explicit, image_dir, out)["preview"].read_text(encoding="utf-8")
    assert '<figure class="chapter-hero"><img src="images/chapter-openers/ch01.png"' in preview
    assert '<figure class="chapter-hero"><img src="images/01_s01.png"' not in preview


def test_footer_note_is_omitted_when_absent(tmp_path):
    data = make_timeline()
    data["article"].pop("footer_note")
    image_dir, out = _prepare(tmp_path, data)
    paths = compose(data, image_dir, out)
    for name in ("article", "preview", "wechat"):
        assert FOOTER_NOTE not in paths[name].read_text(encoding="utf-8")


def test_cli_writes_files(tmp_path):
    data = make_timeline()
    source = tmp_path / "timeline.yaml"
    source.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    image_dir, out = _prepare(tmp_path, data)
    result = _run_cli(
        str(source), "--images", str(image_dir), "--out", str(out)
    )
    assert result.returncode == 0, result.stderr
    assert (out / "article.md").exists()
    assert (out / "preview.html").exists()
    assert (out / "wechat.html").exists()


def test_cli_returns_2_on_load_error(tmp_path):
    source = tmp_path / "bad.yaml"
    source.write_text("version: [", encoding="utf-8")
    result = _run_cli(
        str(source), "--images", str(tmp_path / "out/images"), "--out", str(tmp_path / "out")
    )
    assert result.returncode == 2
    assert result.stdout.startswith("ERROR:")


def test_cli_returns_1_on_compose_error(tmp_path):
    data = make_timeline()
    source = tmp_path / "timeline.yaml"
    source.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    image_dir = tmp_path / "images"
    image_dir.mkdir()
    result = _run_cli(str(source), "--images", str(image_dir), "--out", str(tmp_path / "out"))
    assert result.returncode == 1
    assert result.stdout.startswith("ERROR:")
