from datetime import date, datetime

from sqlalchemy import (JSON, BigInteger, CheckConstraint, DateTime, ForeignKey, Index,
                        String, Text, func, text)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


def created_at_column():
    return mapped_column(DateTime(timezone=True), server_default=func.now())


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('user', 'admin')", name="ck_users_role"),
        CheckConstraint("status IN ('active', 'locked')", name="ck_users_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), server_default="user")
    status: Mapped[str] = mapped_column(String(20), server_default="active")
    created_at: Mapped[datetime] = created_at_column()


class File(Base):
    __tablename__ = "files"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    path: Mapped[str] = mapped_column(String(500))
    original_name: Mapped[str] = mapped_column(String(255))
    type: Mapped[str] = mapped_column(String(100))
    size: Mapped[int] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = created_at_column()


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'processing', 'done', 'failed', 'cancelled')",
            name="ck_jobs_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    file_id: Mapped[int] = mapped_column(ForeignKey("files.id", ondelete="CASCADE"), index=True)
    type: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), server_default="pending")
    error_code: Mapped[str | None] = mapped_column(String(50))
    attempt: Mapped[int] = mapped_column(server_default="1")  # tăng mỗi lần chạy lại
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ModelVersion(Base):
    __tablename__ = "model_versions"
    __table_args__ = (
        # Mỗi tác vụ chỉ có một model đang dùng
        Index("uq_model_versions_active", "task", unique=True,
              postgresql_where=text("active"), sqlite_where=text("active")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    task: Mapped[str] = mapped_column(String(20))
    path: Mapped[str] = mapped_column(String(500))
    metric: Mapped[float | None]
    active: Mapped[bool] = mapped_column(server_default=text("false"))
    created_at: Mapped[datetime] = created_at_column()


class Result(Base):
    __tablename__ = "results"

    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    page: Mapped[int] = mapped_column(server_default="1")
    content: Mapped[str] = mapped_column(Text)
    bbox: Mapped[list | None] = mapped_column(JSON().with_variant(JSONB(), "postgresql"))
    confidence: Mapped[float | None]
    model_version_id: Mapped[int | None] = mapped_column(ForeignKey("model_versions.id"))
    time_seconds: Mapped[float | None]  # chỉ có với video
    structured_json: Mapped[dict | None] = mapped_column(JSON().with_variant(JSONB(), "postgresql"))
    created_at: Mapped[datetime] = created_at_column()


class Session(Base):
    """Phiên đăng nhập. Chỉ lưu mã băm của refresh token."""

    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    user_agent: Mapped[str] = mapped_column(String(255), server_default="")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at_column()


class Correction(Base):
    __tablename__ = "corrections"
    __table_args__ = (
        CheckConstraint(
            "review_status IN ('pending', 'approved', 'rejected')", name="ck_corrections_status"
        ),
        Index("uq_corrections_pending", "result_id", unique=True,
              postgresql_where=text("review_status = 'pending'"),
              sqlite_where=text("review_status = 'pending'")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    result_id: Mapped[int] = mapped_column(ForeignKey("results.id", ondelete="CASCADE"), index=True)
    content: Mapped[str] = mapped_column(Text)
    review_status: Mapped[str] = mapped_column(String(20), server_default="pending")
    reviewer_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at_column()


class ParkingSession(Base):
    __tablename__ = "parking_sessions"
    __table_args__ = (
        # Mỗi biển chỉ có một lượt đang gửi
        Index("uq_parking_open", "plate", unique=True,
              postgresql_where=text("time_out IS NULL"), sqlite_where=text("time_out IS NULL")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    plate: Mapped[str] = mapped_column(String(20))
    time_in: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # trống: thiếu lượt vào
    time_out: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fee: Mapped[int | None]
    # Kết quả nhận dạng đã dùng lúc vào, lúc ra (trống nếu gõ tay)
    result_in_id: Mapped[int | None] = mapped_column(
        ForeignKey("results.id", ondelete="SET NULL", name="fk_parking_result_in"))
    result_out_id: Mapped[int | None] = mapped_column(
        ForeignKey("results.id", ondelete="SET NULL", name="fk_parking_result_out"))


class ParkingBlock(Base):
    __tablename__ = "parking_blocks"

    plate: Mapped[str] = mapped_column(String(20), primary_key=True)
    reason: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = created_at_column()


class ParkingPass(Base):
    __tablename__ = "parking_passes"

    plate: Mapped[str] = mapped_column(String(20), primary_key=True)
    owner: Mapped[str] = mapped_column(String(100))
    start_date: Mapped[date]  # tính theo ngày Việt Nam, gồm cả hai đầu
    end_date: Mapped[date]


class ParkingConfig(Base):
    __tablename__ = "parking_config"

    id: Mapped[int] = mapped_column(primary_key=True)
    free_minutes: Mapped[int]
    block_minutes: Mapped[int]
    price_per_block: Mapped[int]
    overnight_fee: Mapped[int] = mapped_column(default=0, server_default="0")  # 0: không phụ thu
    daily_max: Mapped[int] = mapped_column(default=0, server_default="0")  # 0: không giới hạn
    capacity: Mapped[int] = mapped_column(default=0, server_default="0")  # số chỗ; 0: không giới hạn


class ApiKey(Base):
    """Khóa cho hệ thống khác gọi API. Chỉ lưu mã băm, khóa gốc hiện đúng một lần lúc tạo."""

    __tablename__ = "api_keys"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(50))
    prefix: Mapped[str] = mapped_column(String(12))  # để người dùng nhận ra khóa
    key_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = created_at_column()


class Webhook(Base):
    """Mỗi tài khoản một địa chỉ nhận thông báo. secret dùng để ký nên phải lưu nguyên."""

    __tablename__ = "webhooks"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    url: Mapped[str] = mapped_column(String(500))
    secret: Mapped[str] = mapped_column(String(64))
