"""Xuất văn bản ra TXT hoặc DOCX."""
import re
from io import BytesIO

from docx import Document
from docx.enum.text import WD_BREAK

# ký tự điều khiển mà DOCX (XML) không chấp nhận
INVALID = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def to_txt(pages: list[str]) -> bytes:
    return "\n\n".join(pages).encode("utf-8-sig")  # có BOM để Notepad hiện đúng dấu


def to_docx(pages: list[str]) -> bytes:
    document = Document()
    for number, text in enumerate(pages):
        if number:
            document.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        for line in INVALID.sub("", text).split("\n"):
            document.add_paragraph(line)
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()
