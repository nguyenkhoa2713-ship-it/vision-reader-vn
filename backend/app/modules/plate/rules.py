"""Luật vị trí của biển số Việt Nam, sửa các cặp dễ nhầm như 0/O và 8/B."""
import re

TO_DIGIT = str.maketrans("OQDBIZSGA", "000812564")
TO_LETTER = str.maketrans("08", "DB")
PLATE = re.compile(r"\d{2}[A-Z][A-Z0-9]?\d{4,5}")


def normalize(raw: str) -> str | None:
    text = re.sub(r"[^A-Z0-9]", "", raw.upper())
    if not 7 <= len(text) <= 9:
        return None
    head = text[:2].translate(TO_DIGIT)
    letter = text[2].translate(TO_LETTER)
    tail_length = 4 if len(text) == 7 else 5 if len(text) == 9 else len(text) - 3
    middle = text[3: len(text) - tail_length]
    tail = text[len(text) - tail_length:]
    if len(text) == 8:  # ký tự thứ tư có thể là chữ hoặc số, chỉ sửa 4 số cuối
        tail = tail[0] + tail[1:].translate(TO_DIGIT)
    else:
        tail = tail.translate(TO_DIGIT)
    plate = head + letter + middle + tail
    return plate if PLATE.fullmatch(plate) else None
