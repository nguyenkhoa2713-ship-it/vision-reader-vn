import logging
from typing import Literal

from fastapi import APIRouter, Depends, Path, Response
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import AppError
from app.core.models import Correction, Job, Result, User
from app.modules.auth.deps import get_api_user, get_current_user
from app.modules.jobs import service
from app.modules.jobs.corrections import latest_corrections
from app.modules.jobs.schemas import DIGIT_LOW_CONFIDENCE, LOW_CONFIDENCE, JobCreate, JobOut, ResultOut

router = APIRouter(prefix="/jobs", tags=["jobs"])
logger = logging.getLogger("app")
JobId = Path(ge=1, le=2_147_483_647)


def not_found() -> AppError:
    return AppError(404, "JOB_NOT_FOUND", "Không tìm thấy công việc")


def job_out(db: Session, job: Job) -> JobOut:
    rows = db.scalars(select(Result).where(Result.job_id == job.id).order_by(Result.page, Result.id)).all()
    note = None
    corrected = latest_corrections(db, job.id)
    reviews = dict(db.execute(
        select(Correction.result_id, Correction.review_status)
        .where(Correction.result_id.in_([r.id for r in rows])).order_by(Correction.id)).all())
    if job.status == "done" and not rows:
        note = "Không tìm thấy biển số trong ảnh" if job.type == "plate" else "Không tìm thấy chữ trong file"
    return JobOut(
        id=job.id, file_id=job.file_id, type=job.type, status=job.status,
        error_code=job.error_code,
        error_message=service.ERROR_MESSAGES.get(job.error_code) if job.error_code else None,
        note=note, created_at=job.created_at, updated_at=job.updated_at,
        results=[
            ResultOut(
                id=r.id, page=r.page, content=r.content, bbox=r.bbox, confidence=r.confidence,
                low_confidence=r.confidence is not None
                and r.confidence < (DIGIT_LOW_CONFIDENCE if job.type == "digit" else LOW_CONFIDENCE),
                model_version_id=r.model_version_id, time_seconds=r.time_seconds,
                review_status=reviews.get(r.id),
                corrected_content=corrected.get(r.id),
            )
            for r in rows
        ],
    )


def own_job(db: Session, job_id: int, user: User) -> Job:
    job = db.scalar(select(Job).where(Job.id == job_id, Job.user_id == user.id))
    if job is None:
        raise not_found()
    return job


def send(db: Session, job: Job) -> None:
    try:
        service.enqueue(job.id, job.attempt)
    except Exception:
        logger.exception("cannot enqueue job %s", job.id)
        job.status, job.error_code = "failed", "QUEUE_UNAVAILABLE"
        db.commit()
        raise AppError(503, "SERVICE_UNAVAILABLE")


@router.post("", response_model=JobOut, status_code=201)
def create_job(data: JobCreate, response: Response,
               user: User = Depends(get_api_user), db: Session = Depends(get_db)):
    service.expire_stale(db, user.id)
    file = service.lock_file(db, data.file_id, user.id)
    if file is None:
        raise AppError(404, "FILE_NOT_FOUND", "Không tìm thấy file")
    if data.type not in ("ocr", "ocr_en") and file.type == "application/pdf":
        raise AppError(400, "UNSUPPORTED_TYPE", "Chức năng này chỉ nhận ảnh JPG hoặc PNG")
    if data.type != "plate" and file.type == "video/mp4":
        raise AppError(400, "UNSUPPORTED_TYPE", "Video chỉ dùng để nhận dạng biển số")
    existing = service.active_job(db, file.id, data.type)
    if existing:  # bấm gửi nhiều lần: trả lại việc đang có
        response.status_code = 200
        return job_out(db, existing)
    job = Job(user_id=user.id, file_id=file.id, type=data.type)
    db.add(job)
    db.commit()
    db.refresh(job)
    send(db, job)
    return job_out(db, job)


@router.get("/{job_id}", response_model=JobOut)
def get_job(job_id: int = JobId, user: User = Depends(get_api_user), db: Session = Depends(get_db)):
    service.expire_stale(db, user.id)
    job = db.get(Job, job_id)
    # Admin được xem của người khác; người thường nhận 404 để không lộ mã nào tồn tại
    if job is None or (job.user_id != user.id and user.role != "admin"):
        raise not_found()
    return job_out(db, job)


@router.post("/{job_id}/cancel", response_model=JobOut)
def cancel_job(job_id: int = JobId, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    job = own_job(db, job_id, user)
    changed = db.execute(
        update(Job).where(Job.id == job.id, Job.status.in_(service.ACTIVE))
        .values(status="cancelled").execution_options(synchronize_session=False)
    )
    if changed.rowcount != 1:
        raise AppError(409, "CANNOT_CANCEL", "Chỉ hủy được việc đang chờ hoặc đang xử lý")
    db.commit()
    db.refresh(job)
    return job_out(db, job)


@router.post("/{job_id}/retry", response_model=JobOut)
def retry_job(job_id: int = JobId, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    service.expire_stale(db, user.id)
    job = own_job(db, job_id, user)
    service.lock_file(db, job.file_id, user.id)
    db.refresh(job)
    if job.status not in ("failed", "cancelled"):
        raise AppError(409, "CANNOT_RETRY", "Chỉ chạy lại được việc bị lỗi hoặc đã hủy")
    if service.active_job(db, job.file_id, job.type):
        raise AppError(409, "JOB_ALREADY_RUNNING", "File này đang được xử lý")
    job.status, job.error_code, job.attempt = "pending", None, job.attempt + 1
    db.commit()
    db.refresh(job)
    send(db, job)
    return job_out(db, job)


@router.get("/{job_id}/export")
def export_job(format: Literal["txt", "docx", "csv", "xlsx", "pdf"] = "txt", job_id: int = JobId,
               user: User = Depends(get_api_user), db: Session = Depends(get_db)):
    from app.modules.jobs import export

    job = own_job(db, job_id, user)
    if job.status != "done":
        raise AppError(409, "CANNOT_EXPORT", "Chỉ xuất được công việc đã hoàn tất")
    corrected = latest_corrections(db, job.id)
    result_rows = db.scalars(select(Result).where(Result.job_id == job.id).order_by(Result.page, Result.id)).all()
    if not result_rows:
        raise AppError(409, "NO_RESULTS", "Công việc chưa có kết quả để xuất")
    review_by_result = dict(db.execute(
        select(Correction.result_id, Correction.review_status)
        .where(Correction.result_id.in_([row.id for row in result_rows]))
        .order_by(Correction.id)
    ).all())
    pages = [corrected.get(row.id, row.content) for row in result_rows]
    rows = [{
        "page": row.page, "result_id": row.id, "content": row.content,
        "corrected_content": corrected.get(row.id), "confidence": row.confidence,
        "bbox": row.bbox, "time_seconds": row.time_seconds,
        "review_status": review_by_result.get(row.id, ""),
    } for row in result_rows]
    try:
        if format == "docx":
            body, media = export.to_docx(pages), "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        elif format == "csv":
            body, media = export.to_csv(rows), "text/csv; charset=utf-8"
        elif format == "xlsx":
            body, media = export.to_xlsx(rows, job.id), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        elif format == "pdf":
            body, media = export.to_pdf(rows, job.id), "application/pdf"
        else:
            body, media = export.to_txt(pages), "text/plain; charset=utf-8"
    except RuntimeError as exc:
        raise AppError(503, "EXPORT_DEPENDENCY_MISSING", str(exc))
    return Response(body, media_type=media, headers={
        "Content-Disposition": f'attachment; filename="ket-qua-{job.id}.{format}"',
        "Cache-Control": "private, no-store",
    })
