"""Trích xuất chữ in bằng Tesseract (tiếng Việt và tiếng Anh)."""
from pathlib import Path

import pytesseract

from app.core.config import settings
from app.modules.jobs.images import load_gray, prepare
from app.modules.jobs.types import Detection, ModelError

GOOD_WORD = 60  # độ tin cậy (0-100) để coi một từ là đọc được
RETRY_BELOW = 0.7  # trung bình thấp hơn mức này thì thử xoay ảnh


def pages(path: Path):
    if path.suffix != ".pdf":
        yield load_gray(path)
        return
    import pypdfium2

    document = pypdfium2.PdfDocument(path)
    try:
        for page in document:
            # khoảng 200 dpi, trang khổ lớn thì giảm lại
            scale = min(200 / 72, 3000 / max(page.get_size()))
            yield prepare(page.render(scale=scale).to_pil())
    finally:
        document.close()


def read_upright(image) -> tuple[str, float | None, float]:
    """Đọc ảnh theo hướng hiện tại. Trả (chữ, độ tin cậy, điểm để so các hướng)."""
    data = pytesseract.image_to_data(
        image, lang=settings.ocr_lang, output_type=pytesseract.Output.DICT, timeout=60
    )
    lines: dict[tuple, list[str]] = {}
    scores = []
    good = 0.0
    for i, word in enumerate(data["text"]):
        conf = float(data["conf"][i])
        if not word.strip() or conf < 0:
            continue
        key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        lines.setdefault(key, []).append(word)
        scores.append(conf / 100)
        if conf >= GOOD_WORD:
            good += len(word) * conf
    text = "\n".join(" ".join(words) for words in lines.values())
    return text, (sum(scores) / len(scores) if scores else None), good


def read_page(image) -> tuple[str, float | None]:
    best = read_upright(image)
    if best[1] is None or best[1] < RETRY_BELOW:
        for angle in (90, 180, 270):
            result = read_upright(image.rotate(angle, expand=True, fillcolor=255))
            if result[2] > best[2]:
                best = result
    return best[0], best[1]


def check_installed() -> str:
    try:
        missing = set(settings.ocr_lang.split("+")) - set(pytesseract.get_languages())
        version = str(pytesseract.get_tesseract_version())
    except pytesseract.TesseractNotFoundError:
        raise ModelError("MODEL_NOT_AVAILABLE")
    if missing:
        raise ModelError("MODEL_NOT_AVAILABLE")
    return f"tesseract-{version}-{settings.ocr_lang}"[:500]


def run(path: Path) -> tuple[str, list[Detection]]:
    name = check_installed()
    results = []
    for number, image in enumerate(pages(path), start=1):
        text, confidence = read_page(image)
        if text:
            results.append(Detection(text, confidence, page=number))
    return name, results
