"""Chữ in tiếng Anh hoặc không dấu, đọc bằng RapidOCR."""
from functools import lru_cache
from pathlib import Path

import numpy as np

from app.modules.jobs.types import Detection
from app.modules.ocr.engine import pages

NAME = "rapidocr-en"


@lru_cache(maxsize=1)
def model():
    from rapidocr import RapidOCR

    return RapidOCR()


def to_lines(boxes, texts) -> str:
    """Ghép các ô chữ cùng hàng thành một dòng, trái sang phải."""
    items = []
    for box, text in zip(boxes, texts):
        xs = [float(p[0]) for p in box]
        ys = [float(p[1]) for p in box]
        items.append(((min(ys) + max(ys)) / 2, max(ys) - min(ys), min(xs), text))
    rows = []
    for y, height, x, text in sorted(items):
        if rows and abs(y - rows[-1][0]) < 0.5 * min(height, rows[-1][1]):
            rows[-1][2].append((x, text))
        else:
            rows.append((y, height, [(x, text)]))
    return "\n".join(" ".join(t for _, t in sorted(words)) for _, _, words in rows)


def run(path: Path) -> tuple[str, list[Detection]]:
    results = []
    for number, image in enumerate(pages(path), start=1):
        out = model()(np.array(image))
        if out.txts:
            confidence = float(sum(out.scores) / len(out.scores))
            results.append(Detection(to_lines(out.boxes, out.txts), confidence, page=number))
    return NAME, results
