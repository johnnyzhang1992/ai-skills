from __future__ import annotations

from PIL import Image

from scripts.compose_cards import BASE_WIDTH, MARGIN, compose_all, _card_size
from tests.factories import make_timeline

INK_PATCH = (220, 225, 215)


def build(tmp_path):
    data = make_timeline()
    out = tmp_path / "out"
    image_dir = out / "images"
    image_dir.mkdir(parents=True)
    Image.new("RGB", (1080, 1440), (240, 235, 225)).save(image_dir / "00_cover.png")
    for index, scene in enumerate(data["scenes"], start=1):
        Image.new("RGB", (1080, 1440), INK_PATCH).save(
            image_dir / f"{index:02d}_{scene['id']}.png"
        )
    return data, image_dir


def _image_band(image: Image.Image):
    """返回画面色块的外接框（源图是纯色，用它定位画面区域）。"""
    px = image.load()
    rows = [
        y
        for y in range(image.height)
        if any(px[x, y] == INK_PATCH for x in range(0, image.width, 7))
    ]
    y = rows[len(rows) // 2]
    xs = [x for x in range(image.width) if px[x, y] == INK_PATCH]
    return min(rows), max(rows), min(xs), max(xs)


def test_compose_cards_writes_combined_pngs(tmp_path):
    data, image_dir = build(tmp_path)
    paths = compose_all(data, image_dir, tmp_path / "cards")
    assert len(paths) == len(data["scenes"]) + 1


def test_every_card_is_exactly_3x4(tmp_path):
    data, image_dir = build(tmp_path)
    for path in compose_all(data, image_dir, tmp_path / "cards"):
        with Image.open(path) as image:
            assert image.width * 4 == image.height * 3, (path.name, image.size)


def test_card_keeps_picture_at_native_1080x1440(tmp_path):
    data, image_dir = build(tmp_path)
    paths = compose_all(data, image_dir, tmp_path / "cards")
    with Image.open(paths[1]) as image:
        top, bottom, left, right = _image_band(image)
        assert right - left + 1 == 1080, "画面被横向缩小了"
        assert bottom - top + 1 == 1440, "画面被纵向缩小了"
        assert image.width >= 1080 + 2 * MARGIN
        assert left == (image.width - 1080) // 2, "画面未在卡面居中"


def test_long_text_card_grows_width_not_squashes_picture(tmp_path):
    data, image_dir = build(tmp_path)
    data["scenes"][1]["works"][0]["quote"] = "大江东去，" * 40 + "节选"
    paths = compose_all(data, image_dir, tmp_path / "cards")
    with Image.open(paths[2]) as image:
        assert image.width * 4 == image.height * 3
        top, bottom, left, right = _image_band(image)
        assert (right - left + 1, bottom - top + 1) == (1080, 1440)
        assert image.width > 1080 + 2 * MARGIN, "文案变长后应靠加宽保持 3:4"


def test_card_size_holds_both_invariants():
    for needed in (600, 1456, 1700, 2214, 3000):
        width, height = _card_size(needed)
        assert width * 4 == height * 3, needed
        assert width >= BASE_WIDTH, needed
        assert height >= needed, needed
