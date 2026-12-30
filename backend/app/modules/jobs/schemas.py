from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

TaskType = Literal["digit", "ocr", "ocr_en", "hand", "plate"]
Status = Literal["pending", "processing", "done", "failed", "cancelled"]
LOW_CONFIDENCE = 0.6
DIGIT_LOW_CONFIDENCE = 0.9  # ngưỡng chọn trên tập validation, xem models/digit_cnn_v2.json


class JobCreate(BaseModel):
    file_id: int = Field(ge=1, le=2_147_483_647)
    type: TaskType


class ResultOut(BaseModel):
    id: int
    page: int
    content: str
    bbox: list | None
    confidence: float | None
    low_confidence: bool
    model_version_id: int | None
    time_seconds: float | None  # chỉ có với video
    review_status: str | None
    corrected_content: str | None  # bản sửa mới nhất, content giữ nguyên của model


class JobOut(BaseModel):
    id: int
    file_id: int
    type: TaskType
    status: Status
    error_code: str | None
    error_message: str | None
    note: str | None
    created_at: datetime
    updated_at: datetime
    results: list[ResultOut]
