from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://app:app@localhost:5432/app"
    redis_url: str = "redis://localhost:6379/0"
    jwt_secret: str = Field(min_length=32)  # bắt buộc, không đặt mặc định
    token_minutes: int = 60
    session_days: int = 7  # thời hạn refresh token
    # các địa chỉ web được phép gọi API, cách nhau bằng dấu phẩy
    allowed_origins: str = "http://localhost:3000,http://localhost:5173"
    upload_dir: str = "uploads"
    parking_photo_days: int = 30  # ảnh xe vào/ra quá hạn thì xóa
    max_video_mb: int = 50
    max_video_seconds: int = 60
    max_upload_mb: int = 10
    max_pdf_pages: int = 20
    max_image_pixels: int = 50_000_000
    model_mode: str = "real"  # "fake" để trả kết quả giả
    model_dir: str = "models"
    ocr_lang: str = "vie+eng"
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "qwen3.5:4b"
    ollama_embed_model: str = "bge-m3"  # tìm đoạn theo nghĩa; chưa tải thì tìm theo từ khóa


settings = Settings()
