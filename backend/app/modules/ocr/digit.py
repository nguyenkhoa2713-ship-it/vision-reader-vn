"""Đoán chữ số viết tay bằng CNN. Model train trên MNIST ở notebook, xuất sang ONNX."""
from functools import lru_cache
from pathlib import Path
from threading import Lock

import cv2
import numpy as np
from PIL import Image

from app.core.config import settings
from app.modules.jobs.images import load_gray
from app.modules.jobs.types import Detection, ModelError

MODEL_NAME = "digit_cnn_v2.onnx"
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


def run(path: Path) -> tuple[str, list[Detection]]:
    name, probabilities = predict(load_gray(path))
    best = int(np.argmax(probabilities))
    return name, [Detection(str(best), probabilities[best])]
