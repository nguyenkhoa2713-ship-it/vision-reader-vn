"""Xuất kết quả OCR / nhận dạng sang TXT, DOCX, CSV, XLSX và PDF."""
import csv
import re
from io import BytesIO, StringIO
from pathlib import Path

from docx import Document
from docx.enum.text import WD_BREAK

# ký tự điều khiển mà DOCX (XML) không chấp nhận
INVALID = re.compile("[\\x00-\\x08\\x0b\\x0c\\x0e-\\x1f\\ud800-\\udfff\\ufffe\\uffff]")
COLUMNS = ["page", "result_id", "content", "corrected_content", "confidence", "bbox", "time_seconds", "review_status"]


def to_txt(pages: list[str]) -> bytes:
    return "\n\n".join(pages).encode("utf-8-sig")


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


def _csv_safe(value):
    """Chặn Excel hiểu nội dung OCR thành công thức."""
    if value is None:
        return ""
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


def to_csv(rows: list[dict]) -> bytes:
    stream = StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=COLUMNS, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({key: _csv_safe(row.get(key)) for key in COLUMNS})
    return stream.getvalue().encode("utf-8-sig")


def to_xlsx(rows: list[dict], job_id: int) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Ket qua"
    sheet.append(COLUMNS)
    for row in rows:
        sheet.append([INVALID.sub("", str(row.get(key) if row.get(key) is not None else "")) for key in COLUMNS])
        for cell in sheet[sheet.max_row]:
            cell.data_type = "s"  # luôn là chữ, không phải công thức
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F4E78")
        cell.alignment = Alignment(horizontal="center", vertical="center")
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    for column in sheet.columns:
        letter = get_column_letter(column[0].column)
        width = min(60, max(12, max(len(str(cell.value or "")) for cell in column) + 2))
        sheet.column_dimensions[letter].width = width
    summary = workbook.create_sheet("Tong hop")
    confidences = [float(row["confidence"]) for row in rows if row.get("confidence") is not None]
    summary.append(["Thong tin", "Gia tri"])
    summary.append(["Ma cong viec", job_id])
    summary.append(["Tong so ket qua", len(rows)])
    summary.append(["Do tin cay trung binh", round(sum(confidences) / len(confidences), 4) if confidences else "N/A"])
    summary.append(["Can kiem tra thu cong", sum(1 for row in rows if row.get("review_status") == "pending")])
    for cell in summary[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F4E78")
    summary.column_dimensions["A"].width = 30
    summary.column_dimensions["B"].width = 24
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _unicode_font() -> str:
    """Tim font Unicode co san tren Docker/Linux, Windows hoac macOS."""
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
    ]
    for path in candidates:
        if Path(path).is_file():
            return path
    raise RuntimeError("Không tìm thấy font Unicode (DejaVu Sans hoặc Arial) để xuất PDF tiếng Việt")


def to_pdf(rows: list[dict], job_id: int) -> bytes:
    from xml.sax.saxutils import escape

    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    font_path = _unicode_font()
    pdfmetrics.registerFont(TTFont("Vietnamese", font_path))
    styles = getSampleStyleSheet()
    title = ParagraphStyle("VTitle", parent=styles["Title"], fontName="Vietnamese", fontSize=16, leading=20)
    normal = ParagraphStyle("VNormal", parent=styles["BodyText"], fontName="Vietnamese", fontSize=7, leading=9)
    header = ParagraphStyle("VHeader", parent=normal, textColor=colors.white, alignment=TA_CENTER)
    buffer = BytesIO()
    document = SimpleDocTemplate(buffer, pagesize=landscape(A4), rightMargin=12*mm, leftMargin=12*mm,
                                 topMargin=12*mm, bottomMargin=12*mm, title=f"Ket qua cong viec {job_id}")
    story = [Paragraph(f"Báo cáo kết quả nhận dạng - Công việc #{job_id}", title), Spacer(1, 4*mm)]
    headers = ["Trang", "Mã KQ", "Nội dung", "Nội dung đã sửa", "Tin cậy", "BBox", "Giây", "Trạng thái"]
    data = [[Paragraph(value, header) for value in headers]]

    def markup(value) -> str:
        # escape: Paragraph hiểu <...> là thẻ; nó cũng gộp xuống dòng và khoảng trắng đầu dòng
        lines = escape(str(value if value is not None else "")).split("\n")
        return "<br/>".join("&nbsp;" * (len(line) - len(line.lstrip(" "))) + line.lstrip(" ") for line in lines)

    for row in rows:
        values = [row.get("page"), row.get("result_id"), row.get("content"), row.get("corrected_content"),
                  row.get("confidence"), row.get("bbox"), row.get("time_seconds"), row.get("review_status")]
        data.append([Paragraph(markup(value), normal) for value in values])
    widths = [12*mm, 14*mm, 65*mm, 65*mm, 18*mm, 35*mm, 15*mm, 22*mm]
    table = Table(data, colWidths=widths, repeatRows=1, splitInRow=1)  # ô cao hơn trang thì cắt sang trang sau
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E78")),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#B8C2CC")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F5F9")]),
    ]))
    story.append(table)
    document.build(story)
    return buffer.getvalue()
