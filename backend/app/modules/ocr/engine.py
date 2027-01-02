"""Trích xuất chữ in bằng Tesseract (tiếng Việt và tiếng Anh)."""
from pathlib import Path

import pytesseract

from app.core.config import settings
from app.modules.jobs.images import load_gray, prepare
from app.modules.jobs.types import Detection, ModelError
from app.modules.ocr.table import MAX_CELLS, find_grids, read_grid, remove_lines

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


def read_upright(image) -> tuple[str, float | None, float, bool]:
    """Đọc ảnh theo hướng hiện tại. Trả (chữ, độ tin cậy, điểm để so các hướng, chữ có nằm dọc không).

    Tesseract đọc được cả dòng chữ nằm dọc với độ tin cậy cao, nên độ tin cậy không đủ để biết
    ảnh đã đúng chiều: từ nào có khung cao hơn rộng thì không được tính điểm.
    """
    data = pytesseract.image_to_data(
        image, lang=settings.ocr_lang, output_type=pytesseract.Output.DICT, timeout=60
    )
    lines: dict[tuple, list[str]] = {}
    scores = []
    good = 0.0
    flat = tall = 0
    for i, word in enumerate(data["text"]):
        conf = float(data["conf"][i])
        if not word.strip() or conf < 0:
            continue
        key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        lines.setdefault(key, []).append(word)
        scores.append(conf / 100)
        sideways = data["height"][i] > data["width"][i]
        if len(word) >= 3:  # từ quá ngắn (như "1") vốn đã cao hơn rộng
            tall += sideways
            flat += not sideways
        if conf >= GOOD_WORD and not sideways:
            good += len(word) * conf
    text = "\n".join(" ".join(words) for words in lines.values())
    return text, (sum(scores) / len(scores) if scores else None), good, tall > flat


def read_page(image) -> tuple[str, float | None, int]:
    """Đọc trang. Trả (chữ, độ tin cậy, góc đã xoay)."""
    if find_grids(image):  # đường kẻ bảng làm Tesseract đọc sót, dễ chọn nhầm chiều
        image = remove_lines(image)
    best = read_upright(image)
    turned = 0
    if best[1] is None or best[1] < RETRY_BELOW or best[3]:
        for angle in (90, 180, 270):
            result = read_upright(image.rotate(angle, expand=True, fillcolor=255))
            if result[2] > best[2]:
                best, turned = result, angle
    return best[0], best[1], turned


def read_with_tables(image, grids) -> str:
    """Chữ của trang có bảng: chữ ngoài bảng và từng hàng của bảng, theo thứ tự từ trên xuống."""
    rest = image.copy()
    for *_, (x, y, w, h) in grids:
        rest.paste(255, (x, y, x + w, y + h))
    parts, top = [], 0
    for grid in grids:
        y = grid[3][1]
        if y - top > 10:
            parts.append(read_upright(rest.crop((0, top, rest.width, y)))[0])
        parts.extend(" | ".join(row) for row in read_grid(*grid) if any(row))
        top = max(top, y)
    parts.append(read_upright(rest.crop((0, top, rest.width, rest.height)))[0])
    return "\n".join(p for p in parts if p)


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
    results, cells = [], 0
    for number, image in enumerate(pages(path), start=1):
        text, confidence, angle = read_page(image)
        if angle:
            image = image.rotate(angle, expand=True, fillcolor=255)
        grids = find_grids(image)
        size = sum((len(ys) - 1) * (len(xs) - 1) for _, ys, xs, _ in grids)
        if grids and cells + size <= MAX_CELLS:  # bảng quá lớn thì giữ cách đọc thường
            cells += size
            text = read_with_tables(image, grids)
        if text:
            results.append(Detection(text, confidence, page=number))
    return name, results
