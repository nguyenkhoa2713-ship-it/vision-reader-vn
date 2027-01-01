from PIL import Image, ImageDraw

from app.modules.ocr.seal import find_seals


def test_finds_round_red_seal_only():
    image = Image.new("RGB", (1000, 800), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((100, 50, 700, 90), fill=(200, 0, 0))  # dòng tiêu đề đỏ
    draw.ellipse((100, 500, 300, 700), outline=(0, 150, 0), width=8)  # hình tròn xanh lá
    assert find_seals(image) == []
    draw.ellipse((600, 500, 800, 700), outline=(200, 0, 0), width=8)
    [(x, y, w, h, color)] = find_seals(image)
    assert color == "đỏ"
    assert abs(x - 600) < 5 and abs(y - 500) < 5 and abs(w - 200) < 8 and abs(h - 200) < 8


def test_finds_framed_rectangle_and_blue_seal():
    image = Image.new("RGB", (1000, 800), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((100, 100, 400, 200), outline=(200, 0, 0), width=8)
    draw.ellipse((600, 500, 800, 700), outline=(0, 30, 190), width=8)
    assert [s[4] for s in find_seals(image)] == ["đỏ", "xanh"]
