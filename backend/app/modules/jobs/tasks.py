"""Phần chạy trong Celery worker."""
import logging
from pathlib import Path

from celery.exceptions import SoftTimeLimitExceeded
from sqlalchemy import select, update

from app.core.celery_app import celery
from app.core.config import settings
from app.core.db import SessionLocal
from app.core.models import File, Job, ModelVersion, Result
from app.modules.jobs import engines, webhook

logger = logging.getLogger("app")


def set_status(db, job_id: int, attempt: int, old: str, new: str, error: str | None = None) -> bool:
    """Chỉ đổi khi trạng thái và lượt chạy còn đúng, nên việc đã hủy không bị ghi đè."""
    changed = db.execute(
        update(Job)
        .where(Job.id == job_id, Job.attempt == attempt, Job.status == old)
        .values(status=new, error_code=error)
    )
    return changed.rowcount == 1


def model_version_id(db, task: str, name: str) -> int:
    version = db.scalar(select(ModelVersion).where(ModelVersion.task == task, ModelVersion.path == name))
    if version is None:
        has_active = db.scalar(
            select(ModelVersion.id).where(ModelVersion.task == task, ModelVersion.active)
        )
        version = ModelVersion(task=task, path=name, active=has_active is None)
        db.add(version)
        db.flush()
    return version.id


def process(job_id: int, attempt: int, make_session) -> bool:
    """Trả True nếu lần chạy này đưa việc tới trạng thái cuối (xong hoặc lỗi)."""
    with make_session() as db:
        if not set_status(db, job_id, attempt, "pending", "processing"):
            return False  # đã hủy, đã xóa hoặc tin nhắn bị gửi trùng
        db.commit()

    error = None
    try:
        with make_session() as db:
            job = db.get(Job, job_id)
            if job is None:
                return False
            task = job.type
            path = Path(settings.upload_dir) / db.get(File, job.file_id).path
        if not path.is_file():
            raise engines.ModelError("FILE_MISSING")
        name, detections = engines.run(task, path)  # chạy lâu, không giữ kết nối CSDL

        with make_session() as db:
            if not set_status(db, job_id, attempt, "processing", "done"):
                return False  # bị hủy trong lúc chạy, bỏ kết quả
            version_id = model_version_id(db, task, name)
            db.add_all(
                Result(job_id=job_id, page=d.page, content=d.content, bbox=d.bbox, time_seconds=d.time_seconds,
                       confidence=d.confidence, model_version_id=version_id)
                for d in detections
            )
            db.commit()
        return True
    except engines.ModelError as exc:
        error = exc.code
    except SoftTimeLimitExceeded:
        error = "TIMEOUT"
    except Exception:
        logger.exception("job %s failed", job_id)
        error = "PROCESSING_ERROR"

    with make_session() as db:
        changed = set_status(db, job_id, attempt, "processing", "failed", error)
        db.commit()
    return changed


@celery.task(name="run_job", ignore_result=True, soft_time_limit=240, time_limit=300)
def run_job_task(job_id: int, attempt: int) -> None:
    if process(job_id, attempt, SessionLocal):
        try:
            send_webhook_task.apply_async(args=[job_id], retry=False)
        except Exception:
            logger.exception("cannot enqueue webhook for job %s", job_id)


@celery.task(name="send_webhook", bind=True, ignore_result=True, max_retries=3, soft_time_limit=30)
def send_webhook_task(self, job_id: int) -> None:
    try:
        webhook.deliver(job_id, SessionLocal)
    except Exception as exc:  # bên nhận lỗi: thử lại sau 10, 20, 40 giây
        logger.warning("webhook job %s failed: %s", job_id, type(exc).__name__)
        raise self.retry(countdown=10 * 2 ** self.request.retries)
