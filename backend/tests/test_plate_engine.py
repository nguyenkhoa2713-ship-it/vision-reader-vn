import shutil

import pytest
from PIL import Image, ImageDraw, ImageFont

from app.modules.plate import engine

TRUE_BOX = [1000, 900, 1200, 300]  # trên ảnh đã xoay đúng, rộng 4000, cao 3000


def plate_photo(text=""):
    image = Image.new("RGB", (4000, 3000), (90, 90, 90))
    draw = ImageDraw.Draw(image)
    x, y, w, h = TRUE_BOX
    draw.rectangle([x, y, x + w - 1, y + h - 1], fill="white", outline="black", width=10)
    if text:
        font = ImageFont.load_default(size=170)
        draw.text((x + w / 2, y + h / 2), text, font=font, fill="black", anchor="mm")
    return image


def fake_words(*words):
    return lambda *args, **kwargs: {"text": [w for w, _ in words], "conf": [c for _, c in words]}


@pytest.mark.parametrize("orientation, undo", [
    (None, None),
    (3, Image.Transpose.ROTATE_180),
    (6, Image.Transpose.ROTATE_90),  # ảnh lưu nằm ngang, EXIF bảo xoay lại
    (8, Image.Transpose.ROTATE_270),
])
def test_bbox_uses_original_image_size(tmp_path, monkeypatch, orientation, undo):
    image = plate_photo()
    exif = Image.Exif()
    if orientation:
        image = image.transpose(undo)
        exif[0x0112] = orientation
    path = tmp_path / "car.jpg"
    image.save(path, quality=95, exif=exif)
    monkeypatch.setattr(engine, "read", lambda crop: ("30A12345", 0.9))

    boxes = [d.bbox for d in engine.run(path)[1]]

    assert any(all(abs(a - b) <= 8 for a, b in zip(box, TRUE_BOX)) for box in boxes), boxes


@pytest.mark.parametrize("words, confidence", [
    ([("30A-123.45", 91)], 0.91),
    ([("29-X1", 89), ("234.56", 95)], 0.92),
    ([("30A12345", 0)], None),  # Tesseract không chấm được thì không bịa số 0
])
def test_confidence(monkeypatch, words, confidence):
    monkeypatch.setattr(engine.pytesseract, "image_to_data", fake_words(*words))
    crop = engine.np.full((100, 300), 255, engine.np.uint8)
    assert engine.read(crop)[1] == (pytest.approx(confidence) if confidence else None)


@pytest.mark.skipif(not shutil.which("tesseract"), reason="cần cài Tesseract")
@pytest.mark.parametrize("text", ["30A-123.45", "51F-678.90", "29C-246.80"])
def test_real_tesseract_gives_confidence(tmp_path, text):
    path = tmp_path / "car.png"
    plate_photo(text).save(path)
    best = engine.run(path)[1][0]
    assert best.content == text.replace("-", "").replace(".", "")
    assert best.confidence > 0.5
