import numpy as np
from PIL import Image

from app.modules.ocr import handwriting


class Found:
    def __init__(self, boxes):
        self.boxes = boxes


def fake_models(monkeypatch, need_spread):
    """Bộ tìm ô chữ giả: chỉ thấy chữ khi độ chênh sáng tối đủ lớn."""
    seen = []

    def finder(array, **_):
        seen.append(array)
        if int(array.max()) - int(array.min()) < need_spread:
            return Found(None)
        return Found([[[10, 10], [90, 10], [90, 30], [10, 30]]])

    class Reader:
        def predict(self, image, return_prob):
            return "chữ", 0.5

    monkeypatch.setattr(handwriting, "models", lambda: (finder, Reader()))
    return seen


def faint():
    image = Image.new("RGB", (100, 40), (200, 200, 200))
    image.paste((170, 170, 170), (20, 15, 80, 25))  # nét chì nhạt
    return image


def test_faint_writing_is_retried_with_contrast(monkeypatch):
    fake_models(monkeypatch, need_spread=100)
    assert handwriting.read(faint()) == [("chữ", 0.5)]


def test_clear_writing_is_not_changed(monkeypatch):
    seen = fake_models(monkeypatch, need_spread=10)
    handwriting.read(faint())
    assert len(seen) == 1
    assert np.array_equal(seen[0], np.array(faint()))


def test_blank_image_gives_nothing(monkeypatch):
    fake_models(monkeypatch, need_spread=100)
    assert handwriting.read(Image.new("RGB", (100, 40), "white")) == []
