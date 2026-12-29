"""Logic dùng chung cho API công việc và lịch sử."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.models import File, Job

ACTIVE = ("pending", "processing")
STALE_AFTER = {"processing": timedelta(minutes=6), "pending": timedelta(hours=1)}

ERROR_MESSAGES = {
    "QUEUE_UNAVAILABLE": "Không gửi được vào hàng đợi, hãy chạy lại",
    "TIMEOUT": "Xử lý quá thời gian, hãy chạy lại",
    "FILE_MISSING": "File gốc không còn",
    "MODEL_NOT_AVAILABLE": "Model chưa được cài đặt",
    "EMPTY_DRAWING": "Ảnh trống, hãy vẽ hoặc chọn ảnh khác",
    "PROCESSING_ERROR": "Không xử lý được file này",
}


def enqueue(job_id: int, attempt: int) -> None:
    from app.modules.jobs.tasks import run_job_task

    run_job_task.apply_async(args=[job_id, attempt], retry=False)


def expire_stale(db: Session, user_id: int) -> None:
    """Worker chết thì việc treo mãi: chuyển sang lỗi để người dùng chạy lại."""
    now = datetime.now(timezone.utc)
    for status, limit in STALE_AFTER.items():
        db.execute(
            update(Job)
            .where(Job.user_id == user_id, Job.status == status, Job.updated_at < now - limit)
            .values(status="failed", error_code="TIMEOUT")
            .execution_options(synchronize_session=False)
        )
    db.commit()


def lock_file(db: Session, file_id: int, user_id: int) -> File | None:
    """Khóa dòng file để hai yêu cầu cùng lúc không tạo trùng việc."""
    return db.scalar(
        select(File).where(File.id == file_id, File.user_id == user_id).with_for_update()
    )


def active_job(db: Session, file_id: int, task: str) -> Job | None:
    return db.scalar(
        select(Job).where(Job.file_id == file_id, Job.type == task, Job.status.in_(ACTIVE))
    )
