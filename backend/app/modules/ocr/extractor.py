"""Trich xuat truong co cau truc tu van ban OCR bang regex / tu khoa offline.

Day la lop trich xuat heuristic, khong phai he thong xac minh giay to. Truong khong tim
thay duoc se la None de giao dien cho phep nguoi dung kiem tra va sua tay.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Literal

DocType = Literal["invoice", "receipt", "vehicle_registration", "cccd"]


def _plain_char(ch: str) -> str:
    """Bỏ dấu, viết hoa; luôn trả đúng một ký tự để vị trí khớp với bản gốc."""
    base = unicodedata.normalize("NFD", ch)[0].replace("đ", "d").replace("Đ", "D")
    upper = base.upper()
    return upper if len(upper) == 1 else base


def _find(patterns: list[str], raw: str, plain: str) -> str | None:
    for pattern in patterns:
        for match in re.finditer(pattern, plain, re.IGNORECASE):
            value = raw[match.start(1):match.end(1)]
            value = re.sub(r"\s+", " ", value).strip(" :.-")
            if value:
                return value
    return None


def extract_document(text: str, doc_type: DocType) -> dict:
    """Tra ve dict gom loai giay to, cac truong tim duoc va canh bao kiem tra thu cong."""
    raw = unicodedata.normalize("NFC", text[:100_000])
    plain = "".join(map(_plain_char, raw))
    if doc_type == "invoice":
        fields = {
            "invoice_number": _find([
                r"(?:SO HOA DON|SO HD|INVOICE NO\.?|KY HIEU HOA DON)\s*[:#-]?\s*([A-Z0-9][A-Z0-9./-]{1,24})"
            ], raw, plain),
            "issue_date": _find([
                r"(?:NGAY LAP|NGAY PHAT HANH|DATE)\s*[:#-]?\s*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
                r"\bNGAY\b\s*[:#-]?\s*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})"
            ], raw, plain),
            "tax_code": _find([
                r"(?:MA SO THUE|MST|TAX CODE)\s*[:#-]?\s*([0-9]{10,13}(?:-[0-9]{3})?)"
            ], raw, plain),
            "seller": _find([
                r"(?:DON VI BAN HANG|TEN DON VI|NGUOI BAN|SELLER)\s*[:#-]?\s*([^\n]{2,100})"
            ], raw, plain),
            "total_amount": _find([
                r"(?:TONG CONG(?: TIEN THANH TOAN)?|TONG TIEN THANH TOAN|TONG THANH TOAN|THANH TIEN|GRAND TOTAL)\s*[:#-]?\s*(\d+(?:[.,]\d+| \d{3}(?!\d))*(?![\d.,]*\s*%)(?:\s*(?:VND|DONG)\b)?)",
                r"TONG TIEN\s*[:#-]?\s*(\d+(?:[.,]\d+| \d{3}(?!\d))*(?![\d.,]*\s*%)(?:\s*(?:VND|DONG)\b)?)"
            ], raw, plain),
            "vat": _find([
                r"(?:TIEN THUE GTGT|THUE GTGT|VAT)\s*[:#-]?\s*(\d+(?:[.,]\d+| \d{3}(?!\d))*(?![\d.,]*\s*%)(?:\s*(?:VND|DONG)\b)?)"
            ], raw, plain),
        }
    elif doc_type == "receipt":
        fields = {
            "receipt_number": _find([
                r"(?:SO PHIEU THU|PHIEU THU SO|RECEIPT NO\.?|SO PT)\s*[:#-]?\s*([A-Z0-9./-]{2,24})"
            ], raw, plain),
            "issue_date": _find([
                r"(?:NGAY THU|NGAY LAP|DATE)\s*[:#-]?\s*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})"
            ], raw, plain),
            "payer": _find([
                r"(?:NGUOI NOP TIEN|HO TEN NGUOI NOP|NGUOI NOP|PAYER)\s*[:#-]?\s*([^\n]{2,100})"
            ], raw, plain),
            "reason": _find([
                r"(?:LY DO NOP|NOI DUNG THU|KHOAN THU|REASON)\s*[:#-]?\s*([^\n]{2,120})"
            ], raw, plain),
            "amount": _find([
                r"(?:SO TIEN|TONG TIEN|THANH TIEN|AMOUNT)\s*[:#-]?\s*(\d+(?:[.,]\d+| \d{3}(?!\d))*(?![\d.,]*\s*%)(?:\s*(?:VND|DONG)\b)?)"
            ], raw, plain),
        }
    elif doc_type == "vehicle_registration":
        fields = {
            "plate": _find([r"\b(\d{2}[ -]?[A-Z][A-Z0-9]?[ -]?(?:\d{3}\.\d{2}|\d{4,5}))\b"], raw, plain),
            "owner": _find([
                r"(?:TEN CHU XE|CHU XE|HO VA TEN|OWNER)\s*[:#-]?\s*([^\n]{2,100})"
            ], raw, plain),
            "chassis_number": _find([
                r"(?:SO KHUNG|CHASSIS NO\.?)\s*[:#-]?\s*([A-Z0-9-]{5,30})"
            ], raw, plain),
            "engine_number": _find([
                r"(?:SO MAY|ENGINE NO\.?)\s*[:#-]?\s*([A-Z0-9-]{5,30})"
            ], raw, plain),
            "brand": _find([
                r"(?:NHAN HIEU|HANG XE|BRAND)\s*[:#-]?\s*([^\n]{2,60})"
            ], raw, plain),
        }
    else:  # cccd
        fields = {
            "id_number": _find([
                r"(?:SO|NO\.?)\s*(?:CAN CUOC|CCCD|DINH DANH)?\s*[:#-]?\s*(\d{12})",
                r"\b(\d{12})\b",
            ], raw, plain),
            "full_name": _find([
                r"(?:HO VA TEN|HO TEN|FULL NAME)\s*[:#-]?\s*([^\n]{2,100})"
            ], raw, plain),
            "birth_date": _find([
                r"(?:NGAY SINH|DATE OF BIRTH)\s*[:#-]?\s*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})"
            ], raw, plain),
            "gender": _find([
                r"(?:GIOI TINH|SEX)\s*[:#-]?\s*(NAM|NU|MALE|FEMALE)"
            ], raw, plain),
            "hometown": _find([
                r"(?:QUE QUAN|NATIVE PLACE)\s*[:#-]?\s*([^\n]{2,120})"
            ], raw, plain),
            "residence": _find([
                r"(?:NOI THUONG TRU|THUONG TRU|PLACE OF RESIDENCE)\s*[:#-]?\s*([^\n]{2,140})"
            ], raw, plain),
        }
    found = sum(value is not None for value in fields.values())
    return {
        "doc_type": doc_type,
        "fields": fields,
        "found_fields": found,
        "total_fields": len(fields),
        "needs_manual_review": found != len(fields),
        "method": "offline_regex",
    }
