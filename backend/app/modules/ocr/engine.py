"""Trích xuất chữ in bằng Tesseract (tiếng Việt và tiếng Anh)."""
from pathlib import Path

import pytesseract

from app.core.config import settings
from app.modules.jobs.images import load_gray, prepare
from app.modules.jobs.types import Detection, ModelError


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


def read_page(image) -> tuple[str, float | None]:
    data = pytesseract.image_to_data(
        image, lang=settings.ocr_lang, output_type=pytesseract.Output.DICT, timeout=60
    )
    lines: dict[tuple, list[str]] = {}
    scores = []
    for i, word in enumerate(data["text"]):
        if not word.strip() or float(data["conf"][i]) < 0:
            continue
        key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        lines.setdefault(key, []).append(word)
        scores.append(float(data["conf"][i]) / 100)
    text = "\n".join(" ".join(words) for words in lines.values())
    return text, (sum(scores) / len(scores) if scores else None)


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
