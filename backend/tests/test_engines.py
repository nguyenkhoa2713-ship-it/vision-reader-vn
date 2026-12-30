import numpy as np
import pytest

from app.modules.jobs.types import ModelError
from app.modules.ocr import digit
from app.modules.ocr.digit import to_mnist
from app.modules.plate.rules import normalize


@pytest.mark.parametrize("raw, plate", [
    ("30A-123.45", "30A12345"),
    ("3OA12345", "30A12345"),
    ("51F1234B", "51F12348"),
    ("29-X1 234.56", "29X123456"),
    ("HELLO", None),
])
def test_plate_rules(raw, plate):
    assert normalize(raw) == plate


def test_digit_preprocessing():
    drawing = np.full((200, 200), 255, np.uint8)
    drawing[40:160, 90:110] = 0
    pixels = to_mnist(drawing)
    assert pixels.shape == (28, 28) and pixels[14, 14] > 0.5 and pixels[0, 0] == 0
    with pytest.raises(ModelError):
        to_mnist(np.full((200, 200), 255, np.uint8))


def test_digit_model_reads_a_drawing(monkeypatch):
    from pathlib import Path

    from PIL import Image

    from app.core.config import settings

    monkeypatch.setattr(settings, "model_dir", str(Path(__file__).parent.parent / "models"))
    drawing = np.full((200, 200), 255, np.uint8)
    drawing[30:170, 92:108] = 0  # số 1
    name, probabilities = digit.predict(Image.fromarray(drawing))
    assert name == "digit_cnn_v2.onnx" and max(range(10), key=probabilities.__getitem__) == 1


def test_digit_job_splits_a_photo_into_digits(tmp_path, monkeypatch):
    from pathlib import Path

    from PIL import Image

    from app.core.config import settings

    monkeypatch.setattr(settings, "model_dir", str(Path(__file__).parent.parent / "models"))
    paper = np.full((600, 900), 220, np.uint8)
    paper = (paper * np.linspace(0.6, 1, 900)).astype(np.uint8)  # bóng đổ
    for x in (200, 450, 700):
        paper[200:400, x:x + 22] = 30  # ba số 1
    Image.fromarray(paper).save(tmp_path / "giay.png")
    _, results = digit.run(tmp_path / "giay.png")
    assert [r.content for r in results] == ["111"]
