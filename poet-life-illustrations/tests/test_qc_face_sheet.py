from __future__ import annotations

from pathlib import Path

from PIL import Image

from scripts.qc_face_sheet import make_sheet, write_report


def _images(directory: Path) -> None:
    directory.mkdir()
    for index in range(3):
        Image.new("RGB", (1080, 1440), (240, 235, 225)).save(directory / f"{index:02d}_s0{index + 1}.png")


def test_sheet_contains_all_images(tmp_path):
    image_dir = tmp_path / "images"
    _images(image_dir)
    out = tmp_path / "face-contact-sheet.png"
    make_sheet(image_dir, out)
    with Image.open(out) as sheet:
        assert sheet.width >= 600
        assert sheet.height >= 300


def test_report_lists_every_image(tmp_path):
    image_dir = tmp_path / "images"
    _images(image_dir)
    out = tmp_path / "qc-report.md"
    write_report(image_dir, out)
    text = out.read_text(encoding="utf-8")
    assert "| 00_s01.png |" in text
    assert "| 02_s03.png |" in text
    assert text.count("待检") == 18


def test_missing_directory_raises(tmp_path):
    try:
        make_sheet(tmp_path / "missing", tmp_path / "sheet.png")
    except FileNotFoundError as exc:
        assert "missing" in str(exc)
    else:
        raise AssertionError("缺目录应该报错")
