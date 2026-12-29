"""Đoán chữ số viết tay. Model tạo bằng scripts/train_digit.py."""
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from app.core.config import settings
from app.modules.jobs.images import load_gray
from app.modules.jobs.types import Detection, ModelError


def to_mnist(gray: np.ndarray) -> np.ndarray:
    """Đưa ảnh về giống MNIST: 28x28, nét trắng nền đen, số nằm giữa."""
    if int(gray.max()) - int(gray.min()) < 30:
        raise ModelError("EMPTY_DRAWING")
    if np.median(gray) > 127:
        gray = 255 - gray
    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    ys, xs = np.nonzero(binary)
    if len(xs) == 0:
        raise ModelError("EMPTY_DRAWING")
    digit = binary[ys.min(): ys.max() + 1, xs.min(): xs.max() + 1]
    scale = 20 / max(digit.shape)
    size = (max(1, round(digit.shape[1] * scale)), max(1, round(digit.shape[0] * scale)))
    digit = cv2.resize(digit, size, interpolation=cv2.INTER_AREA)
    canvas = np.zeros((28, 28), np.uint8)
    top, left = (28 - digit.shape[0]) // 2, (28 - digit.shape[1]) // 2
    canvas[top: top + digit.shape[0], left: left + digit.shape[1]] = digit
    moments = cv2.moments(canvas)
    shift = np.float32([[1, 0, 14 - moments["m10"] / moments["m00"]],
                        [0, 1, 14 - moments["m01"] / moments["m00"]]])
    return cv2.warpAffine(canvas, shift, (28, 28)).astype(np.float32) / 255


@lru_cache(maxsize=1)
def load_model(path: str):
    import joblib

    return joblib.load(path)  # chỉ nạp file do mình tạo, joblib có thể chạy mã tùy ý


def predict(image: Image.Image) -> tuple[str, list[float]]:
    """Trả (tên model, xác suất của 0..9)."""
    pixels = to_mnist(np.array(image))
    path = Path(settings.model_dir) / "digit.joblib"
    if not path.is_file():
        raise ModelError("MODEL_NOT_AVAILABLE")
    probabilities = load_model(str(path)).predict_proba(pixels.reshape(1, -1))[0]
    return path.name, [float(p) for p in probabilities]


def run(path: Path) -> tuple[str, list[Detection]]:
    name, probabilities = predict(load_gray(path))
    best = int(np.argmax(probabilities))
    return name, [Detection(str(best), probabilities[best])]
