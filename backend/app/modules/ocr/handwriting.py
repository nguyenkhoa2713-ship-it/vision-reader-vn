"""Chữ viết tay (thử nghiệm): RapidOCR tìm ô chữ, VietOCR đọc từng dòng."""
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
import yaml
from PIL import Image, ImageOps

from app.modules.jobs.images import MAX_SIDE
from app.modules.jobs.types import Detection, ModelError

NAME = "vietocr-vgg-transformer"
CONFIG = Path("/opt/vietocr/config.yml")  # tạo sẵn khi build image


@lru_cache(maxsize=1)
def models():
    if not CONFIG.is_file():
        raise ModelError("MODEL_NOT_AVAILABLE")
    from rapidocr import RapidOCR
    from vietocr.tool.config import Cfg
    from vietocr.tool.predictor import Predictor

    config = Cfg(yaml.safe_load(CONFIG.read_text(encoding="utf-8")))
    return RapidOCR(), Predictor(config)


def group_lines(quads):
    """Gộp các ô cùng dòng, có tính tới độ nghiêng. Mỗi ô là 4 điểm: trên trái, trên phải, dưới phải, dưới trái."""
    lines = []
    for q in sorted((np.array(q, dtype=np.float32) for q in quads), key=lambda q: q[:, 0].min()):
        center = q.mean(axis=0)
        height = np.linalg.norm(q[3] - q[0])
        for line in lines:
            last = line[-1]
            direction = (last[1] - last[0]) + (last[2] - last[3])
            direction /= np.linalg.norm(direction)
            d = center - last.mean(axis=0)
            off = abs(d[1] * direction[0] - d[0] * direction[1])  # lệch khỏi đường kéo dài
            if off < 0.5 * min(height, np.linalg.norm(last[3] - last[0])):
                line.append(q)
                break
        else:
            lines.append([q])
    return sorted(lines, key=lambda l: np.mean([q[:, 1].mean() for q in l]))


def cut_line(image, line):
    """Xoay dòng chữ cho nằm ngang rồi mới cắt."""
    angles = [np.degrees(np.arctan2(*(q[1] - q[0])[::-1])) for q in line]
    angle = float(np.median(angles))
    points = np.concatenate(line)
    center = points.mean(axis=0)
    matrix = cv2.getRotationMatrix2D((float(center[0]), float(center[1])), angle, 1.0)
    turned = cv2.warpAffine(np.array(image), matrix, image.size, flags=cv2.INTER_CUBIC,
                            borderMode=cv2.BORDER_REPLICATE)
    moved = points @ matrix[:, :2].T + matrix[:, 2]
    x1, y1 = moved.min(axis=0)
    x2, y2 = moved.max(axis=0)
    pad = 0.08 * (y2 - y1)
    return Image.fromarray(turned).crop((int(x1 - pad), int(y1 - pad), int(x2 + pad), int(y2 + pad)))


def read(image) -> list[tuple[str, float]]:
    finder, reader = models()
    out = finder(np.array(image), use_cls=False, use_rec=False)
    if out.boxes is None:
        # nét chì nhạt: không thấy chữ thì tăng tương phản rồi thử lại một lần
        image = ImageOps.autocontrast(image.convert("L"), 1).convert("RGB")
        out = finder(np.array(image), use_cls=False, use_rec=False)
    if out.boxes is None:
        return []
    results = []
    for line in group_lines(out.boxes):
        text, prob = reader.predict(cut_line(image, line), return_prob=True)
        results.append((text, float(prob)))
    return results


def score(results) -> float:
    return sum(p for _, p in results) / len(results) if results else 0.0


def run(path: Path) -> tuple[str, list[Detection]]:
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")
    image.thumbnail((MAX_SIDE, MAX_SIDE))
    # thử cả ảnh lộn ngược, giữ hướng model chắc chắn hơn
    best = max([read(image), read(image.rotate(180))], key=score)
    if not best:
        return NAME, []
    return NAME, [Detection("\n".join(t for t, _ in best), score(best))]
