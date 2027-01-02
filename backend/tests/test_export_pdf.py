import pypdfium2
import pytest

from app.modules.jobs import export

pytestmark = pytest.mark.skipif(
    not any(__import__("os").path.isfile(p) for p in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "C:/Windows/Fonts/arial.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf")),
    reason="máy không có font Unicode",
)


def text_of(content: str) -> str:
    document = pypdfium2.PdfDocument(export.to_pdf([{"page": 1, "result_id": 1, "content": content}], 1))
    try:
        return "".join(page.get_textpage().get_text_range() for page in document)
    finally:
        document.close()


def test_long_page_does_not_crash():
    assert "dòng cuối" in text_of("Một dòng chữ trong trang sách.\n" * 150 + "dòng cuối")


def test_angle_brackets_are_kept():
    text = text_of("List<int> a; x <b> y")
    assert "List<int>" in text
    assert "<b>" in text


def test_line_breaks_and_indent_are_kept():
    document = pypdfium2.PdfDocument(export.to_pdf([{"page": 1, "result_id": 1, "content": "{\n    zzz\n}"}], 1))
    page = document[0].get_textpage()
    text = page.get_text_range()
    left = lambda ch: page.get_charbox(text.index(ch))[0]
    assert "{\r\nzzz\r\n}" in text
    assert left("z") > left("{") + 4  # dòng thụt vào nằm lệch sang phải
    document.close()
