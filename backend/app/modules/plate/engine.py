"""Bản cơ sở: tìm vùng hình chữ nhật bằng OpenCV rồi đọc bằng Tesseract.

Chỉ tốt với ảnh chụp gần, rõ, biển thẳng. Sau này thay bằng model phát hiện biển số
thì giữ nguyên hàm run(path).
"""
from pathlib import Path

import cv2
import numpy as np
import pytesseract
from PIL import Image

from app.modules.jobs.images import prepare, upright_size
from app.modules.jobs.types import Detection, ModelError
from app.modules.plate.rules import normalize

# Phải cho phép cả "-", "." và khoảng trắng có trên biển: thiếu chúng, Tesseract chấm cả từ 0 điểm.
# normalize() sẽ bỏ các ký tự này sau.
CONFIG = '--psm 6 -c "tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-. "'


def candidates(gray: np.ndarray) -> list[list[int]]:
    height, width = gray.shape
    smooth = cv2.bilateralFilter(gray, 9, 50, 50)
    edges = cv2.Canny(smooth, 50, 150)
    _, bright = cv2.threshold(smooth, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    boxes = []
    for mask in (edges, bright):
        contours, _ = cv2.findContours(mask, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            if (w * h >= 0.005 * width * height and h >= 20 and 1.0 <= w / h <= 6.0
                    and cv2.contourArea(contour) >= 0.5 * w * h):
                boxes.append([x, y, w, h])
    boxes.sort(key=lambda b: b[2] * b[3], reverse=True)
    picked: list[list[int]] = []
    for box in boxes:
        if all(overlap(box, other) < 0.7 for other in picked):
            picked.append(box)
    # thêm cả ảnh, cho trường hợp ảnh đã cắt sát biển
    return picked[:15] + [[0, 0, width, height]]


def overlap(a, b) -> float:
    w = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    h = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    return w * h / (a[2] * a[3] + b[2] * b[3] - w * h)


def read(crop: np.ndarray) -> tuple[str, float | None]:
    scale = 200 / crop.shape[0]
    crop = cv2.resize(crop, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    _, binary = cv2.threshold(crop, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    # cắt bỏ viền để khung biển không bị đọc thành ký tự
    my, mx = int(binary.shape[0] * 0.06), int(binary.shape[1] * 0.04)
    binary = cv2.copyMakeBorder(binary[my:-my or None, mx:-mx or None], 20, 20, 20, 20,
                                cv2.BORDER_CONSTANT, value=255)
    data = pytesseract.image_to_data(
        binary, lang="eng", config=CONFIG, output_type=pytesseract.Output.DICT, timeout=15
    )
    words = [(w, float(c) / 100) for w, c in zip(data["text"], data["conf"])
             if w.strip() and float(c) >= 0]
    if not words:
        return "", None
    scores = [c for _, c in words]
    # điểm 0 nghĩa là Tesseract không chấm được, trả None thay vì "chắc chắn sai"
    confidence = sum(scores) / len(scores) if min(scores) > 0 else None
    return "".join(w for w, _ in words), confidence


NAME = "opencv-tesseract-baseline"


def score(item: Detection) -> float:
    return -1 if item.confidence is None else item.confidence


def to_original(items: list[Detection], scale_x: float, scale_y: float) -> list[Detection]:
    """Đổi bbox từ ảnh đã thu nhỏ về ảnh gốc (đã xoay theo EXIF)."""
    for item in items:
        if item.bbox:
            x, y, w, h = item.bbox
            left, top = round(x * scale_x), round(y * scale_y)
            item.bbox = [left, top, round((x + w) * scale_x) - left, round((y + h) * scale_y) - top]
    return items


def run(path: Path) -> tuple[str, list[Detection]]:
    with Image.open(path) as image:
        width, height = upright_size(image)
        small = prepare(image)
    found = read_plates(np.array(small))
    return NAME, to_original(found, width / small.width, height / small.height)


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
                    gray = prepare(Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)))
                    height, width = frame.shape[:2]
                    found = read_plates(np.array(gray), limit=6)
                    for item in to_original(found, width / gray.width, height / gray.height):
                        item.time_seconds = round(index / fps, 1)
                        if item.content not in best or score(item) > score(best[item.content]):
                            best[item.content] = item
            index += 1
    finally:
        video.release()
    return NAME, sorted(best.values(), key=lambda d: d.time_seconds)


def read_plates(gray: np.ndarray, limit: int = 15) -> list[Detection]:
    found: list[Detection] = []
    try:
        boxes = candidates(gray)
        for x, y, w, h in boxes[:-1][:limit] + boxes[-1:]:
            text, confidence = read(gray[y: y + h, x: x + w])
            plate = normalize(text)
            if plate:
                found.append(Detection(plate, confidence, bbox=[x, y, w, h]))
    except pytesseract.TesseractNotFoundError:
        raise ModelError("MODEL_NOT_AVAILABLE")
    found.sort(key=score, reverse=True)
    unique: list[Detection] = []
    for item in found:
        if all(item.content != u.content and overlap(item.bbox, u.bbox) < 0.3 for u in unique):
            unique.append(item)
    return unique
