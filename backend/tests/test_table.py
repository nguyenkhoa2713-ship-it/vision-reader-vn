from PIL import Image, ImageDraw

from app.modules.ocr import engine, table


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


def test_page_text_includes_table_cells(monkeypatch):
    image = Image.new("L", (600, 400), 255)
    draw = ImageDraw.Draw(image)
    for y in (100, 160, 220):
        draw.line((50, y, 550, y), fill=0, width=3)
    for x in (50, 300, 550):
        draw.line((x, 100, x, 220), fill=0, width=3)
    monkeypatch.setattr(engine, "read_upright", lambda part: ("TREN" if part.height < 200 else "DUOI", 0.9, 1.0))
    monkeypatch.setattr(engine, "read_grid", lambda *a: [["a", "b"], ["", ""]])
    assert engine.read_with_tables(image, table.find_grids(image)) == "TREN\na | b\nDUOI"


def test_khong_chon_huong_co_chu_nam_doc(monkeypatch):
    """Chữ nằm dọc vẫn được Tesseract chấm rất cao, không được tính là đúng chiều."""
    def fake(image, **_):
        upright = image.width > image.height  # ảnh gốc nằm ngang là đúng chiều
        return {"text": ["Bảng", "hàng"], "conf": [80 if upright else 95] * 2, "width": [90 if upright else 30] * 2,
                "height": [30 if upright else 90] * 2, "block_num": [1, 1], "par_num": [1, 1], "line_num": [1, 1]}

    monkeypatch.setattr(engine.pytesseract, "image_to_data", fake)
    assert engine.read_page(Image.new("L", (300, 200), 255))[2] == 0  # đúng chiều thì giữ nguyên
    assert engine.read_page(Image.new("L", (200, 300), 255))[2] == 90  # bị xoay thật thì xoay lại


def test_fix_digits_only_in_grouped_numbers():
    from app.modules.ocr.table import fix_digits

    assert fix_digits("Gia S.000 | 1O.OOO | 2,S00") == "Gia 5.000 | 10.000 | 2,500"
    assert fix_digits("So S.OOO, ma KHO-S.000, muc S.1") == "So S.OOO, ma KHO-S.000, muc S.1"
