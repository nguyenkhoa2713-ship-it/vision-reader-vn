import numpy as np
from PIL import Image

from app.modules.ocr.engine import enhance


def test_enhance_keeps_dark_background():
    image = Image.new("L", (200, 100), 20)
    assert enhance(image) is image


def test_enhance_straightens_and_whitens():
    array = np.full((200, 600), 140, np.uint8)
    for y in (60, 110, 160):
        array[y:y + 8, 50:550] = 10
    out = np.array(enhance(Image.fromarray(array).rotate(3, fillcolor=140)))
    assert np.median(out) == 255
    rows = (out < 100).sum(axis=1)
    assert rows.max() > 450  # dòng đã nằm ngang trở lại
