from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from PIL import Image, ImageDraw, ImageFont, ImageStat

from scripts.compose_cover import (
    INK,
    compose_cover,
    contrast_ratio,
    cover_text_html,
    split_poem,
    title_cells,
    _draw_vertical,
)
from scripts.lib import find_font
from tests.factories import clone, make_timeline

PAPER = (247, 244, 236)
ROOT = Path(__file__).resolve().parents[1]


def _background(
    tmp_path: Path, color: tuple[int, int, int] = PAPER, size: tuple[int, int] = (1080, 1440)
) -> Path:
    path = tmp_path / "cover_art.png"
    Image.new("RGB", size, color).save(path)
    return path


def _timeline_file(tmp_path: Path, data: dict) -> Path:
    path = tmp_path / "timeline.yaml"
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    return path


def _dark_pixels(path: Path, box: tuple[int, int, int, int]) -> int:
    with Image.open(path) as image:
        pixels = image.convert("RGB").load()
        return sum(
            1
            for x in range(box[0], box[2])
            for y in range(box[1], box[3])
            if sum(pixels[x, y]) < 300
        )


def _run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "scripts.compose_cover", *args],
        capture_output=True,
        text=True,
        cwd=ROOT,
    )


def test_split_poem_keeps_text_and_returns_at_most_two_columns():
    text = "大江东去，浪淘尽，千古风流人物"
    cols = split_poem(text)
    assert 1 <= len(cols) <= 2
    assert "".join(cols) == text


def test_split_poem_cuts_at_punctuation_near_the_middle():
    assert split_poem("大江东去，浪淘尽，千古风流人物") == [
        "大江东去，浪淘尽，",
        "千古风流人物",
    ]


def test_split_poem_short_line_or_single_column_stays_whole():
    assert split_poem("大江东去") == ["大江东去"]
    assert split_poem("") == [""]
    assert split_poem("大江东去，浪淘尽，千古风流人物", max_cols=1) == [
        "大江东去，浪淘尽，千古风流人物"
    ]


def test_contrast_ratio_black_on_white_is_about_21():
    assert 20.5 < contrast_ratio((0, 0, 0), (255, 255, 255)) < 21.5


def test_contrast_ratio_is_one_for_identical_colors_and_order_independent():
    assert contrast_ratio(PAPER, PAPER) == pytest.approx(1.0)
    assert contrast_ratio((255, 255, 255), (0, 0, 0)) == pytest.approx(
        contrast_ratio((0, 0, 0), (255, 255, 255))
    )


def test_compose_cover_draws_text_in_title_area(tmp_path):
    font = find_font()
    assert font is not None, "本机需要至少一个中文字体"
    background = _background(tmp_path)
    out = tmp_path / "00_cover.png"
    image_path, html_path = compose_cover(background, make_timeline(), out, font_path=font)
    assert image_path == out
    assert html_path is None
    with Image.open(out) as image:
        assert image.size == (1080, 1440)
        assert image.format == "PNG"
    assert _dark_pixels(out, (600, 72, 1008, 620)) > 100, "右上角标题区应该有墨色文字"
    assert _dark_pixels(out, (0, 0, 600, 1440)) == 0, "标题区之外不应落墨"
    assert _dark_pixels(out, (600, 620, 1080, 1440)) == 0, "标题区之外不应落墨"


def test_cover_text_follows_title_area(tmp_path):
    font = find_font()
    assert font is not None, "本机需要至少一个中文字体"
    data = clone(make_timeline())
    data["cover"]["title_area"] = "bottom-left"
    background = _background(tmp_path)
    out = tmp_path / "00_cover.png"
    compose_cover(background, data, out, font_path=font)
    assert _dark_pixels(out, (0, 720, 540, 1440)) > 100, "左下角标题区应该有墨色文字"
    assert _dark_pixels(out, (540, 0, 1080, 720)) == 0, "右上角不应落墨"


def _ink_column_runs(
    path: Path, box: tuple[int, int, int, int], threshold: int = 300
) -> list[tuple[int, int]]:
    with Image.open(path) as image:
        pixels = image.convert("RGB").load()
        hits = [
            x
            for x in range(box[0], box[2])
            if any(sum(pixels[x, y]) < threshold for y in range(box[1], box[3]))
        ]
    runs: list[tuple[int, int]] = []
    start = prev = None
    for x in hits:
        if start is None:
            start = x
        elif x != prev + 1:
            runs.append((start, prev))
            start = x
        prev = x
    if start is not None:
        runs.append((start, prev))
    return runs


def test_columns_keep_a_consistent_net_gap(tmp_path):
    font = find_font()
    assert font is not None, "本机需要至少一个中文字体"
    out = tmp_path / "00_cover.png"
    compose_cover(_background(tmp_path), make_timeline(), out, font_path=font)

    runs = _ink_column_runs(out, (560, 40, 1040, 640))
    assert len(runs) == 3, f"应有三列墨迹（姓名 + 两句诗），实际 {runs}"
    gaps = [nxt[0] - cur[1] - 1 for cur, nxt in zip(runs, runs[1:])]
    assert all(abs(gap - 32) <= 8 for gap in gaps), f"列间净空应约为 32px，实际 {gaps}"


def test_dark_title_area_gets_paper_scrim(tmp_path):
    font = find_font()
    assert font is not None, "本机需要至少一个中文字体"
    dark = (35, 38, 44)
    assert contrast_ratio(INK, dark) < 4.5, "前提：深色背景本身不达标"
    background = _background(tmp_path, color=dark)
    out = tmp_path / "00_cover.png"
    compose_cover(background, make_timeline(), out, font_path=font)

    # 姓名列与诗句列之间的空白：蒙版后应只剩纸色
    strip = (788, 120, 812, 520)
    with Image.open(out) as image:
        mean = tuple(int(v) for v in ImageStat.Stat(image.convert("RGB").crop(strip)).mean)
    assert contrast_ratio(INK, mean) >= 4.5, f"标题区对比度不足：{mean}"


def test_transparent_background_is_flattened_onto_paper(tmp_path):
    background = tmp_path / "cover_art.png"
    Image.new("RGBA", (1080, 1440), (0, 0, 0, 0)).save(background)
    out = tmp_path / "00_cover.png"
    compose_cover(background, make_timeline(), out, draw_text=False)
    with Image.open(out) as image:
        assert image.convert("RGB").getpixel((20, 20)) == PAPER


def test_no_text_returns_plain_background(tmp_path):
    background = _background(tmp_path)
    out = tmp_path / "00_cover.png"
    image_path, html_path = compose_cover(
        background, make_timeline(), out, draw_text=False
    )
    assert image_path == out
    assert html_path is None
    with Image.open(background) as src, Image.open(out) as dst:
        assert src.convert("RGB").tobytes() == dst.convert("RGB").tobytes()


def test_missing_font_writes_html_overlay(tmp_path, monkeypatch):
    import scripts.compose_cover as module

    monkeypatch.setattr(module, "find_font", lambda: None)
    background = _background(tmp_path)
    out = tmp_path / "00_cover.png"
    image_path, html_path = compose_cover(background, make_timeline(), out)

    assert image_path.exists()
    with Image.open(background) as src, Image.open(image_path) as dst:
        assert src.convert("RGB").tobytes() == dst.convert("RGB").tobytes(), (
            "没有字体时不应在图上画出任何文字"
        )

    assert html_path is not None
    assert html_path == tmp_path / "00_cover_text.html"
    html_text = html_path.read_text(encoding="utf-8")
    assert "苏轼" in html_text
    assert "大江东去 浪淘尽" in html_text, "诗句应按两列排布且标点换成空格"
    assert "千古风流人物" in html_text
    assert "00_cover.png" in html_text, "叠字层应盖在已保存的封面上"
    assert "rgba(247,244,236" not in html_text, "纸色背景无需蒙版"


def test_missing_font_dark_background_html_gets_scrim(tmp_path, monkeypatch):
    import scripts.compose_cover as module

    monkeypatch.setattr(module, "find_font", lambda: None)
    background = _background(tmp_path, color=(35, 38, 44))
    out = tmp_path / "00_cover.png"
    _, html_path = compose_cover(background, make_timeline(), out)
    assert "rgba(247,244,236" in html_path.read_text(encoding="utf-8")


def test_compose_cover_rejects_wrong_size(tmp_path):
    background = _background(tmp_path, size=(1024, 1024))
    out = tmp_path / "00_cover.png"
    with pytest.raises(ValueError, match="1080×1440"):
        compose_cover(background, make_timeline(), out)
    assert not out.exists()


def test_compose_cover_rejects_missing_background(tmp_path):
    with pytest.raises(FileNotFoundError):
        compose_cover(tmp_path / "missing.png", make_timeline(), tmp_path / "out.png")


def test_cli_writes_cover_and_reports_path(tmp_path):
    background = _background(tmp_path)
    timeline = _timeline_file(tmp_path, make_timeline())
    out = tmp_path / "build/images/00_cover.png"
    result = _run_cli(str(timeline), "--background", str(background), "--out", str(out))
    assert result.returncode == 0, result.stdout + result.stderr
    assert out.exists()
    assert f"cover: {out}" in result.stdout
    assert _dark_pixels(out, (600, 72, 1008, 620)) > 100


def test_cli_no_text_copies_background(tmp_path):
    background = _background(tmp_path)
    timeline = _timeline_file(tmp_path, make_timeline())
    out = tmp_path / "images/00_cover.png"
    result = _run_cli(
        str(timeline), "--background", str(background), "--out", str(out), "--no-text"
    )
    assert result.returncode == 0, result.stdout + result.stderr
    with Image.open(background) as src, Image.open(out) as dst:
        assert src.convert("RGB").tobytes() == dst.convert("RGB").tobytes()


def test_cli_reports_missing_font(tmp_path):
    background = _background(tmp_path)
    timeline = _timeline_file(tmp_path, make_timeline())
    out = tmp_path / "00_cover.png"
    result = _run_cli(
        str(timeline),
        "--background",
        str(background),
        "--out",
        str(out),
        "--font",
        str(tmp_path / "missing.ttf"),
    )
    assert result.returncode == 1
    assert "字体不存在" in result.stdout
    assert not out.exists()


def test_cli_reports_wrong_size(tmp_path):
    background = _background(tmp_path, size=(1024, 1024))
    timeline = _timeline_file(tmp_path, make_timeline())
    result = _run_cli(
        str(timeline),
        "--background",
        str(background),
        "--out",
        str(tmp_path / "00_cover.png"),
    )
    assert result.returncode == 1
    assert "ERROR" in result.stdout
    assert "1080×1440" in result.stdout


def test_title_cells_turns_punctuation_into_one_cell_gap():
    assert title_cells("大江东去，浪淘尽，") == "大江东去 浪淘尽"
    assert title_cells("莫听穿林打叶声，何妨吟啸且徐行。") == "莫听穿林打叶声 何妨吟啸且徐行"
    assert title_cells("千古风流人物") == "千古风流人物"


def test_title_cells_keeps_no_punctuation_glyphs():
    out = title_cells("大江东去，浪淘尽；千古风流人物！")
    assert not set(out) & set("，。、；：？！")
    assert len(out) == 15  # 4+1+3+1+6，标点位各占一格


def test_title_cells_turns_punctuation_into_one_cell_gap():
    assert title_cells("大江东去，浪淘尽，") == "大江东去 浪淘尽"
    assert title_cells("莫听穿林打叶声，何妨吟啸且徐行。") == "莫听穿林打叶声 何妨吟啸且徐行"
    assert title_cells("千古风流人物") == "千古风流人物"


def test_title_cells_keeps_no_punctuation_glyphs():
    out = title_cells("大江东去，浪淘尽；千古风流人物！")
    assert not set(out) & set("，。、；：？！")
    assert len(out) == 15  # 4+1+3+1+6，标点位各占一格


def _column_ink_rows(text: str, font, cell: int = 100):
    image = Image.new("RGB", (140, 620), PAPER)
    _draw_vertical(ImageDraw.Draw(image), text, 10, 10, cell,
                   ImageFont.truetype(str(font), 90))
    px = image.convert("RGB").load()
    return [y for y in range(image.height)
            if any(sum(px[x, y]) < 300 for x in range(image.width))]


def test_space_is_a_blank_cell_that_still_advances():
    font = find_font()
    if font is None:
        pytest.skip("没有可用的中文字体")
    spaced, packed = _column_ink_rows("东 江", font), _column_ink_rows("东江", font)
    assert max(spaced) > max(packed), "空格没有占一个字位"
    assert min(spaced) == min(packed), "空格把首字挤动了"
    assert len(spaced) == len(packed), "空格本身被画出了墨迹"


def test_cover_text_html_columns_have_no_punctuation():
    html = cover_text_html(make_timeline()["cover"], "00_cover.png")
    assert "，" not in html
