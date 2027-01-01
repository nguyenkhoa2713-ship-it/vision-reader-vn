from PIL import Image, ImageDraw

from app.modules.ocr import table


def test_read_table_finds_grid(monkeypatch):
    image = Image.new("L", (600, 400), 255)
    draw = ImageDraw.Draw(image)
    for y in (50, 110, 170):
        draw.line((50, y, 550, y), fill=0, width=3)
    for x in (50, 200, 400, 550):
        draw.line((x, 50, x, 170), fill=0, width=3)
    draw.rectangle((80, 70, 110, 90), fill=0)
    monkeypatch.setattr(table.pytesseract, "image_to_string", lambda *a, **k: " A  1\n")
    for angle in (0, 7):  # thẳng và nghiêng
        grids = table.find_grids(image.rotate(angle, expand=True, fillcolor=255))
        assert [table.read_grid(*g) for g in grids] == [[["A 1", "", ""], ["", "", ""]]]
    two = Image.new("L", (600, 800), 255)
    two.paste(image, (0, 0))
    two.paste(image, (0, 400))
    assert len(table.find_grids(two)) == 2
    assert table.find_grids(Image.new("L", (600, 400), 255)) == []
