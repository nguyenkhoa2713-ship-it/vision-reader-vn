"""Tìm vị trí chữ ký bằng Conditional-DETR của Tech4Humans (Apache 2.0).

https://huggingface.co/tech4humans/conditional-detr-50-signature-detector
Chỉ tìm vị trí, không xác minh chữ ký của ai hay thật giả.
"""
from functools import lru_cache
from pathlib import Path

from PIL import Image

from app.modules.jobs.types import ModelError

MODEL_DIR = Path("/opt/signature")  # tai_chuky.py tải sẵn lúc build
MIN_SCORE = 0.5


@lru_cache(maxsize=1)
def load():
    if not MODEL_DIR.is_dir():
        raise ModelError("MODEL_NOT_AVAILABLE")
    from transformers import AutoImageProcessor, AutoModelForObjectDetection

    processor = AutoImageProcessor.from_pretrained(MODEL_DIR, local_files_only=True)
    model = AutoModelForObjectDetection.from_pretrained(MODEL_DIR, local_files_only=True)
    return processor, model.eval()


def find_signatures(image: Image.Image) -> list[tuple[int, int, int, int]]:
    """Khung (x, y, rộng, cao) của từng chữ ký, từ trên xuống."""
    import torch

    processor, model = load()
    with torch.no_grad():
        outputs = model(**processor(images=image, return_tensors="pt"))
    found = processor.post_process_object_detection(
        outputs, target_sizes=torch.tensor([image.size[::-1]]), threshold=MIN_SCORE
    )[0]
    boxes = []
    for left, top, right, bottom in found["boxes"].tolist():
        left, top = max(int(left), 0), max(int(top), 0)
        right, bottom = min(int(right), image.width), min(int(bottom), image.height)
        if right > left and bottom > top:
            boxes.append((left, top, right - left, bottom - top))
    return sorted(boxes, key=lambda b: (b[1], b[0]))
