"""Tìm biển bằng YOLOv9 (open-image-models), đọc chữ bằng PaddleOCR PP-OCRv5.

Đánh giá trên 30 biển sưu tầm: đúng hoàn toàn 24. Model được tải ở lần chạy đầu.
"""
import re
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

from app.modules.jobs.images import MAX_SIDE, upright_size
from app.modules.jobs.types import Detection, ModelError
from app.modules.plate.rules import normalize

NAME = "yolov9s608-rapidocr"
PAD, CROP_WIDTH = 0.08, 400


@lru_cache(maxsize=1)
def models():
    """Chỉ nạp khi cần, để API và test không phải tải thư viện nặng."""
    try:
        from open_image_models import create_detector
        from rapidocr import RapidOCR
    except ImportError:
        raise ModelError("MODEL_NOT_AVAILABLE")
    detector = create_detector("yolo-v9-s-608-license-plate-end2end")
    ocr = RapidOCR(params={"Global.use_cls": False})
    return detector, ocr


def detect(image: np.ndarray) -> list[tuple[int, int, int, int]]:
    boxes = (d.bounding_box for d in models()[0].predict(image))
    return [(b.x1, b.y1, b.x2, b.y2) for b in boxes]


def ocr_lines(crop: np.ndarray) -> list[tuple[str, float, np.ndarray]]:
    result = models()[1](crop)
    if result.txts is None:
        # chữ sát mép thì bộ dò chữ bỏ sót: thêm viền rồi đọc lại
        result = models()[1](cv2.copyMakeBorder(crop, 12, 12, 12, 12, cv2.BORDER_REPLICATE))
    if result.txts is None:
        return []
    return list(zip(result.txts, result.scores, result.boxes))


def read(crop: np.ndarray, seen: list[str] | None = None) -> tuple[str, float | None]:
    """Trả (biển số, độ tin cậy). Đọc sai định dạng thì độ tin cậy là None để phải sửa tay."""
    scale = CROP_WIDTH / crop.shape[1]
    crop = cv2.resize(crop, None, fx=scale, fy=scale,
                      interpolation=cv2.INTER_CUBIC if scale > 1 else cv2.INTER_AREA)
    items = []
    for text, score, poly in ocr_lines(crop):
        if seen is not None:
            seen.append(text)
        points = np.asarray(poly, dtype=float)
        text = re.sub(r"[^A-Z0-9]", "", text.upper())
        if text:
            height = np.linalg.norm(points[3] - points[0])
            items.append((height, points.mean(axis=0), text, float(score)))
    if not items:
        return "", None
    tallest = max(item[0] for item in items)
    # bỏ chữ nhỏ (tem, nhãn dán), xếp dòng trên trước rồi từ trái sang phải
    lines = sorted((bool(center[1] > crop.shape[0] / 2), float(center[0]), text, score)
                   for height, center, text, score in items if height >= 0.6 * tallest)
    top = "".join(text for low, _, text, _ in lines if not low)
    bottom = "".join(text for low, _, text, _ in lines if low)
    if top and bottom:
        prefix = re.search(r"\d{2}[A-Z][A-Z0-9]?$", top)
        if prefix:
            top = prefix.group()
    raw = top + bottom
    if crop.shape[1] > 2.5 * crop.shape[0]:  # biển dài một dòng
        match = re.match(r"\d{2}[A-Z]{1,2}(\d{5}|\d{4})", raw)
        if match:
            raw = match.group()
    plate = normalize(raw)
    if plate is None:
        return raw, None
    return plate, min(score for *_, score in lines)


def score(item: Detection) -> float:
    return -1 if item.confidence is None else item.confidence


def overlap(a, b) -> float:
    w = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    h = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    return w * h / (a[2] * a[3] + b[2] * b[3] - w * h)


def to_original(items: list[Detection], scale_x: float, scale_y: float) -> list[Detection]:
    """Đổi bbox từ ảnh đã thu nhỏ về ảnh gốc (đã xoay theo EXIF)."""
    for item in items:
        if item.bbox:
            x, y, w, h = item.bbox
            left, top = round(x * scale_x), round(y * scale_y)
            item.bbox = [left, top, round((x + w) * scale_x) - left, round((y + h) * scale_y) - top]
    return items


def to_bgr(image: Image.Image) -> np.ndarray:
    """Xoay theo EXIF, nền trong suốt thành trắng, thu nhỏ, giữ màu (BGR)."""
    rgba = ImageOps.exif_transpose(image).convert("RGBA")
    white = Image.new("RGBA", rgba.size, "white")
    rgb = Image.alpha_composite(white, rgba).convert("RGB")
    rgb.thumbnail((MAX_SIDE, MAX_SIDE))
    return np.array(rgb)[:, :, ::-1].copy()


def read_plates(image: np.ndarray) -> list[Detection]:
    height, width = image.shape[:2]
    found = []
    for x1, y1, x2, y2 in detect(image):
        x1, y1, x2, y2 = max(0, x1), max(0, y1), min(width, x2), min(height, y2)
        if x2 <= x1 or y2 <= y1:
            continue
        px, py = int((x2 - x1) * PAD), int((y2 - y1) * PAD)
        seen: list[str] = []
        text, confidence = read(image[max(0, y1 - py):y2 + py, max(0, x1 - px):x2 + px], seen)
        if text:
            found.append(Detection(text, confidence, bbox=[x1, y1, x2 - x1, y2 - y1], raw=" ".join(seen)))
    return sorted(found, key=score, reverse=True)


def read_rotated(image: np.ndarray, angle: float) -> list[Detection]:
    """Đọc trên ảnh đã xoay rồi đưa khung về toạ độ ảnh chưa xoay."""
    height, width = image.shape[:2]
    matrix = cv2.getRotationMatrix2D((width / 2, height / 2), angle, 1)
    found = read_plates(cv2.warpAffine(image, matrix, (width, height)))
    back = cv2.invertAffineTransform(matrix)
    for item in found:
        x, y, w, h = item.bbox
        corners = np.array([[[x, y], [x + w, y], [x + w, y + h], [x, y + h]]], dtype=float)
        points = cv2.transform(corners, back)[0]
        left, top = np.clip(points.min(axis=0), 0, [width, height]).round().astype(int).tolist()
        right, bottom = np.clip(points.max(axis=0), 0, [width, height]).round().astype(int).tolist()
        item.bbox = [left, top, right - left, bottom - top]
    return found


def run(path: Path) -> tuple[str, list[Detection]]:
    with Image.open(path) as image:
        width, height = upright_size(image)
        small = to_bgr(image)
    found = read_plates(small)
    if not found:  # biển nghiêng nhiều: thử xoay, lấy góc đọc được tổng điểm cao nhất
        found = max((read_rotated(small, angle) for angle in (-35, 35)),
                    key=lambda items: sum(max(score(d), 0) for d in items))
    return NAME, to_original(found, width / small.shape[1], height / small.shape[0])


def run_video(path: Path) -> tuple[str, list[Detection]]:
    """Lấy tối đa khoảng 20 khung, mỗi biển giữ lần đọc tin cậy nhất."""
    video = cv2.VideoCapture(str(path))
    fps = video.get(cv2.CAP_PROP_FPS) or 25
    step = max(int(fps * 2), int(video.get(cv2.CAP_PROP_FRAME_COUNT) / 20), 1)
    best: dict[str, Detection] = {}
    index = 0
    try:
        while video.grab():
            if index % step == 0:
                ok, frame = video.retrieve()
                if ok:
                    small = to_bgr(Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)))
                    height, width = frame.shape[:2]
                    found = to_original(read_plates(small), width / small.shape[1], height / small.shape[0])
                    for item in found:
                        item.time_seconds = round(index / fps, 1)
                        if item.content not in best or score(item) > score(best[item.content]):
                            best[item.content] = item
            index += 1
    finally:
        video.release()
    return NAME, sorted(best.values(), key=lambda d: d.time_seconds)
