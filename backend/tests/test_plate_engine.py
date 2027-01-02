import pytest
from PIL import Image

from app.modules.plate import engine

BOX = [1000, 900, 1200, 300]  # trên ảnh đã xoay đúng, rộng 4000, cao 3000


def line(text, x, y, height=60, score=0.9):
    return text, score, [[x, y], [x + 100, y], [x + 100, y + height], [x, y + height]]


@pytest.mark.parametrize("orientation, undo", [
    (None, None),
    (6, Image.Transpose.ROTATE_90),
    (8, Image.Transpose.ROTATE_270),
])
def test_bbox_uses_original_image_size(tmp_path, monkeypatch, orientation, undo):
    image = Image.new("RGB", (4000, 3000), "gray")
    exif = Image.Exif()
    if orientation:
        image = image.transpose(undo)
        exif[0x0112] = orientation
    path = tmp_path / "car.jpg"
    image.save(path, exif=exif)
    x, y, w, h = [v * 3 // 4 for v in BOX]  # ảnh được thu về rộng 3000
    monkeypatch.setattr(engine, "detect", lambda img: [(x, y, x + w, y + h)])
    monkeypatch.setattr(engine, "read", lambda crop, seen=None: ("30A12345", 0.9))

    assert engine.run(path)[1][0].bbox == pytest.approx(BOX, abs=2)


@pytest.mark.parametrize("size, lines, expected", [
    # hai dòng, có tem chữ nhỏ
    ((150, 200), [line("679.29", 50, 180), line("59-N2", 80, 40), line("VIE", 0, 40, height=20)],
     ("59N267929", 0.9)),
    # chữ trang trí dính trước mã tỉnh
    ((150, 200), [line("168-AA", 50, 40), line("519.27", 50, 180)], ("68AA51927", 0.9)),
    # biển dài dính số trên tem
    ((60, 300), [line("29C-967.89", 20, 10), line("8", 330, 45)], ("29C96789", 0.9)),
    # đọc thiếu số: không tự nhận
    ((150, 200), [line("73L", 80, 40), line("55", 60, 180)], ("73L55", None)),
    ((150, 200), [], ("", None)),
])
def test_read(monkeypatch, size, lines, expected):
    monkeypatch.setattr(engine, "ocr_lines", lambda crop: lines)
    assert engine.read(engine.np.zeros((*size, 3), engine.np.uint8)) == expected


def test_raw_text_kept_before_normalizing(monkeypatch):
    box = engine.np.array([[0, 0], [100, 0], [100, 40], [0, 40]])
    monkeypatch.setattr(engine, "detect", lambda image: [(0, 0, 200, 100)])
    monkeypatch.setattr(engine, "ocr_lines", lambda crop: [("3OA-123.45", 0.9, box)])
    found = engine.read_plates(engine.np.zeros((100, 200, 3), engine.np.uint8))[0]
    assert (found.content, found.raw) == ("30A12345", "3OA-123.45")
