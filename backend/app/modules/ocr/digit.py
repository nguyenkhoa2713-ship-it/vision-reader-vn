"""Đoán chữ số viết tay bằng CNN. Model train trên MNIST ở notebook, xuất sang ONNX.

Việc nhận dạng (job) tách từng chữ số trong ảnh chụp. POST /ocr/digit vẫn coi cả ảnh là một số.
"""
from functools import lru_cache
from pathlib import Path
from threading import Lock

import cv2
import numpy as np
from PIL import Image

from app.core.config import settings
from app.modules.jobs.images import load_gray, upright_size
from app.modules.jobs.types import Detection, ModelError

MODEL_NAME = "digit_cnn_v2.onnx"
WORK_SIDE = 1200  # cỡ ảnh dùng để tách số
MAX_DIGITS = 200
LOCK = Lock()


def to_mnist(gray: np.ndarray) -> np.ndarray:
    """Đưa ảnh về giống MNIST: 28x28, chữ sáng nền đen. Phải giống hàm preprocess lúc train."""
    a = np.asarray(gray, dtype=np.float32)
    border = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
    background = np.median(border)
    a = np.clip(a - background if background < 128 else background - a, 0, None)
    if a.max() < 30:
        raise ModelError("EMPTY_DRAWING")
    a = a / a.max()
    a[a < 0.2] = 0  # bỏ nhiễu nền
    ys, xs = np.nonzero(a)
    a = a[ys.min(): ys.max() + 1, xs.min(): xs.max() + 1]
    scale = 20 / max(a.shape)
    size = (max(1, round(a.shape[1] * scale)), max(1, round(a.shape[0] * scale)))
    small = Image.fromarray((a * 255).astype(np.uint8)).resize(size, Image.LANCZOS)
    d = np.array(small, dtype=np.float32) / 255
    ys, xs = np.indices(d.shape)
    cy, cx = (ys * d).sum() / d.sum(), (xs * d).sum() / d.sum()
    top = int(np.clip(round(14 - cy), 0, 28 - d.shape[0]))
    left = int(np.clip(round(14 - cx), 0, 28 - d.shape[1]))
    canvas = np.zeros((28, 28), np.float32)
    canvas[top: top + d.shape[0], left: left + d.shape[1]] = d
    return canvas


@lru_cache(maxsize=1)
def load_model(path: str):
    return cv2.dnn.readNetFromONNX(path)


def predict(image: Image.Image) -> tuple[str, list[float]]:
    """Trả (tên model, xác suất của 0..9)."""
    pixels = to_mnist(np.array(image))
    path = Path(settings.model_dir) / MODEL_NAME
    if not path.is_file():
        raise ModelError("MODEL_NOT_AVAILABLE")
    net = load_model(str(path))
    with LOCK:  # một Net không dùng chung được giữa nhiều luồng
        net.setInput(pixels[None, None])
        logits = net.forward()[0]
    scores = np.exp(logits - logits.max())
    return path.name, [float(v) for v in scores / scores.sum()]


def ink_map(gray: np.ndarray) -> np.ndarray:
    """Độ đậm của nét so với nền quanh nó, nên bóng đổ và ánh sáng lệch không bị tính là chữ."""
    if np.median(gray) < 100:  # chữ sáng trên nền tối
        gray = 255 - gray
    gray = cv2.GaussianBlur(gray, (3, 3), 0)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (41, 41))  # phải to hơn bề dày nét
    background = cv2.medianBlur(cv2.morphologyEx(gray, cv2.MORPH_CLOSE, kernel), 21)
    return cv2.subtract(background, gray)


def same_digit(a, b) -> bool:
    """Hai mảnh chồng nhau theo chiều ngang và sát nhau theo chiều dọc, ví dụ nét ngang số 5."""
    overlap = min(a[2], b[2]) - max(a[0], b[0])
    gap = max(a[1], b[1]) - min(a[3], b[3])
    height = max(a[3] - a[1], b[3] - b[1])
    return overlap > 0.5 * min(a[2] - a[0], b[2] - b[0]) and gap < 0.2 * height


def find_digits(ink: np.ndarray):
    """Trả (nhãn từng điểm ảnh, các dòng). Mỗi dòng là danh sách [x1, y1, x2, y2, các nhãn]."""
    otsu, _ = cv2.threshold(ink, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    mask = (ink > max(30, otsu)).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    height, width = ink.shape
    boxes = []
    for label in range(1, count):
        x, y, w, h, area = stats[label]
        edge = x == 0 or y == 0 or x + w == width or y + h == height
        if area < 30 or h < 10 or w > 6 * h or (edge and max(w / width, h / height) > 0.5):
            continue  # hạt nhiễu, dòng kẻ, mép bàn
        boxes.append([int(x), int(y), int(x + w), int(y + h), [label]])
    boxes.sort(key=lambda b: (b[2] - b[0]) * (b[3] - b[1]), reverse=True)
    boxes = boxes[:MAX_DIGITS]
    merged: list = []
    for box in boxes:  # mảnh lớn trước, mảnh nhỏ nhập vào
        for other in merged:
            if same_digit(box, other):
                other[:2] = min(box[0], other[0]), min(box[1], other[1])
                other[2:4] = max(box[2], other[2]), max(box[3], other[3])
                other[4] += box[4]
                break
        else:
            merged.append(box)
    if not merged:
        return labels, []
    typical = np.percentile([b[3] - b[1] for b in merged], 75)
    merged = [b for b in merged if b[3] - b[1] >= 0.4 * typical]  # bỏ dấu chấm, vết bẩn
    rows: list = []
    for box in sorted(merged, key=lambda b: b[1] + b[3]):
        center = (box[1] + box[3]) / 2
        if rows and center - np.mean([(b[1] + b[3]) / 2 for b in rows[-1]]) < 0.6 * typical:
            rows[-1].append(box)
        else:
            rows.append([box])
    return labels, [sorted(row) for row in rows]


def cut_digit(ink: np.ndarray, labels: np.ndarray, box) -> Image.Image:
    """Cắt một số (không dính số bên cạnh), làm đậm nét mảnh, trả ảnh nét tối nền trắng."""
    x1, y1, x2, y2, own = box
    crop = np.where(np.isin(labels[y1:y2, x1:x2], own), ink[y1:y2, x1:x2], 0).astype(np.uint8)
    pad = max(8, (y2 - y1) // 5)
    crop = np.pad(crop, pad)
    thick = max(1, round((y2 - y1) / 20))
    crop = cv2.dilate(crop, np.ones((thick, thick), np.uint8))
    return Image.fromarray(255 - crop)


def run(path: Path) -> tuple[str, list[Detection]]:
    """Mỗi dòng số là một kết quả. Độ tin cậy của dòng là của số kém chắc nhất."""
    with Image.open(path) as source:
        full_width, _ = upright_size(source)
    image = load_gray(path)
    image.thumbnail((WORK_SIDE, WORK_SIDE))
    ink = ink_map(np.array(image))
    if ink.max() < 30:
        raise ModelError("EMPTY_DRAWING")
    labels, rows = find_digits(ink)
    if not rows:
        raise ModelError("EMPTY_DRAWING")
    scale = full_width / image.width
    results = []
    for row in rows:
        text, confidence, name = "", 1.0, MODEL_NAME
        for box in row:
            name, probabilities = predict(cut_digit(ink, labels, box))
            best = int(np.argmax(probabilities))
            text += str(best)
            confidence = min(confidence, probabilities[best])
        x1, y1 = min(b[0] for b in row), min(b[1] for b in row)
        x2, y2 = max(b[2] for b in row), max(b[3] for b in row)
        bbox = [round(v * scale) for v in (x1, y1, x2 - x1, y2 - y1)]
        results.append(Detection(text, confidence, bbox=bbox))
    return name, results
