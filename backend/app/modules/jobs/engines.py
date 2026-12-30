"""Một hàm chung cho mọi model: run(task, path). Muốn đổi model chỉ sửa trong module đó."""
from pathlib import Path

from app.core.config import settings
from app.modules.jobs.types import Detection, ModelError

__all__ = ["Detection", "ModelError", "run"]

FAKE = {
    "digit": Detection("7", 0.98),
    "ocr": Detection("Đây là văn bản giả để ghép giao diện.\nDòng thứ hai.", 0.91),
    "ocr_en": Detection("Fake English text.", 0.91),
    "hand": Detection("Chữ viết tay giả.", 0.8),
    "plate": Detection("30A12345", 0.55, bbox=[10, 10, 200, 60]),
}


def run(task: str, path: Path) -> tuple[str, list[Detection]]:
    """Trả (tên model, danh sách kết quả)."""
    if settings.model_mode == "fake":
        return "fake", [FAKE[task]]
    if task == "digit":
        from app.modules.ocr import digit
        return digit.run(path)
    if task == "ocr":
        from app.modules.ocr import engine
        return engine.run(path)
    if task == "ocr_en":
        from app.modules.ocr import english
        return english.run(path)
    if task == "hand":
        from app.modules.ocr import handwriting
        return handwriting.run(path)
    from app.modules.plate import engine
    return engine.run_video(path) if path.suffix == ".mp4" else engine.run(path)
