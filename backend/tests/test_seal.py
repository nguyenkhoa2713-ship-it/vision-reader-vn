from PIL import Image, ImageDraw

from app.modules.ocr.seal import find_seals


def test_finds_round_red_seal_only():
    image = Image.new("RGB", (1000, 800), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((100, 50, 700, 90), fill=(200, 0, 0))  # dòng tiêu đề đỏ
    draw.ellipse((100, 500, 300, 700), outline=(0, 0, 200), width=8)  # hình tròn xanh
    assert find_seals(image) == []
    draw.ellipse((600, 500, 800, 700), outline=(200, 0, 0), width=8)
    [(x, y, w, h)] = find_seals(image)
    assert abs(x - 600) < 5 and abs(y - 500) < 5 and abs(w - 200) < 8 and abs(h - 200) < 8
