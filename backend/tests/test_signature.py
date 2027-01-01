import pytest

from app.modules.jobs.types import ModelError
from app.modules.ocr import signature


def test_missing_model_is_reported(monkeypatch, tmp_path):
    monkeypatch.setattr(signature, "MODEL_DIR", tmp_path / "none")
    signature.load.cache_clear()
    with pytest.raises(ModelError):
        signature.load()
