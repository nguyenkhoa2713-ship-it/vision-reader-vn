"""Lịch sử. Mỗi mục là một lần nhận dạng, nên {id} trên URL là mã công việc."""
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, Query, Response
from fastapi import Path as PathParam
from pydantic import BaseModel, Field
from sqlalchemy import delete, exists, func, or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.core.errors import AppError
from app.core.models import Correction, File, Job, Result, User
from app.modules.auth.deps import get_current_user
from app.modules.jobs import service
from app.modules.jobs.corrections import latest_corrections
from app.modules.jobs.router import own_job
from app.modules.jobs.schemas import Status, TaskType

router = APIRouter(prefix="/results", tags=["results"])
VIETNAM = timezone(timedelta(hours=7))  # người dùng lọc ngày theo giờ Việt Nam


class HistoryItem(BaseModel):
    id: int
    file_id: int
    file_name: str
    type: TaskType
    status: Status
    preview: str
    created_at: datetime


class HistoryPage(BaseModel):
    items: list[HistoryItem]
    total: int
    page: int
    page_size: int


def day_start(day: date) -> datetime:
    return datetime.combine(day, time.min, VIETNAM).astimezone(timezone.utc)


@router.get("", response_model=HistoryPage)
def history(
    type: TaskType | None = None,
    status: Status | None = None,
    q: str | None = Query(None, max_length=100),
    date_from: date | None = Query(None, ge=date(2000, 1, 1), le=date(2100, 1, 1)),
    date_to: date | None = Query(None, ge=date(2000, 1, 1), le=date(2100, 1, 1)),
    page: int = Query(1, ge=1, le=100_000),
    page_size: int = Query(20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service.expire_stale(db, user.id)
    where = [Job.user_id == user.id]
    if type:
        where.append(Job.type == type)
    if status:
        where.append(Job.status == status)
    if date_from:
        where.append(Job.created_at >= day_start(date_from))
    if date_to:
        where.append(Job.created_at < day_start(date_to + timedelta(days=1)))
    if q and q.strip():
        word = q.strip()
        where.append(or_(
            File.original_name.icontains(word, autoescape=True),
            exists().where(Result.job_id == Job.id, Result.content.icontains(word, autoescape=True)),
            exists().where(Result.job_id == Job.id, Correction.result_id == Result.id,
                           Correction.content.icontains(word, autoescape=True)),
        ))

    base = select(Job, File.original_name).join(File, File.id == Job.file_id).where(*where)
    total = db.scalar(select(func.count()).select_from(base.subquery()))
    rows = db.execute(
        base.order_by(Job.created_at.desc(), Job.id.desc())
        .limit(page_size).offset((page - 1) * page_size)
    ).all()

    first: dict[int, tuple[int, str]] = {}  # job_id -> (result_id, đoạn đầu) của trang đầu
    job_ids = [job.id for job, _ in rows]
    if rows:
        for job_id, result_id, content in db.execute(
            select(Result.job_id, Result.id, func.substr(Result.content, 1, 100))
            .where(Result.job_id.in_(job_ids))
            .order_by(Result.page, Result.id)
        ):
            first.setdefault(job_id, (result_id, content))
    corrected = latest_corrections(db, *job_ids)
    previews = {job_id: corrected.get(result_id, content)[:100]
                for job_id, (result_id, content) in first.items()}

    items = [
        HistoryItem(id=job.id, file_id=job.file_id, file_name=name, type=job.type,
                    status=job.status, preview=previews.get(job.id, ""), created_at=job.created_at)
        for job, name in rows
    ]
    return HistoryPage(items=items, total=total, page=page, page_size=page_size)


@router.delete("/{job_id}", status_code=204)
def delete_history(
    job_id: int = PathParam(ge=1, le=2_147_483_647),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Xóa kết quả. Việc đang chạy coi như bị hủy: worker không ghi được vào dòng đã xóa."""
    job = own_job(db, job_id, user)
    file = service.lock_file(db, job.file_id, user.id)
    result_ids = select(Result.id).where(Result.job_id == job.id)
    db.execute(delete(Correction).where(Correction.result_id.in_(result_ids))
               .execution_options(synchronize_session=False))
    db.execute(delete(Result).where(Result.job_id == job.id))
    db.delete(job)
    db.flush()
    unused_path = None
    # File chỉ bị xóa khi không còn công việc nào khác dùng nó
    if file and not db.scalar(select(Job.id).where(Job.file_id == file.id).limit(1)):
        unused_path = Path(settings.upload_dir) / file.path
        db.delete(file)
    db.commit()
    if unused_path:
        unused_path.unlink(missing_ok=True)
    return Response(status_code=204)


class CorrectionIn(BaseModel):
    content: str = Field(min_length=1, max_length=100_000, pattern=r"^[^\x00]*$")


class CorrectionOut(BaseModel):
    id: int
    result_id: int
    content: str
    review_status: str
    created_at: datetime


@router.post("/{result_id}/corrections", response_model=CorrectionOut, status_code=201)
def add_correction(
    data: CorrectionIn,
    result_id: int = PathParam(ge=1, le=2_147_483_647),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Ở đây id là results[].id trong phản hồi của GET /jobs/{id}."""
    owned = db.scalar(
        select(Result.id).join(Job, Job.id == Result.job_id)
        .where(Result.id == result_id, Job.user_id == user.id).with_for_update(of=Result)
    )
    if owned is None:
        raise AppError(404, "RESULT_NOT_FOUND", "Không tìm thấy kết quả")
    # mỗi kết quả chỉ có một bản đang chờ duyệt: gửi lại thì ghi đè
    correction = db.scalar(select(Correction).where(
        Correction.result_id == result_id, Correction.review_status == "pending"))
    if correction is None:
        correction = Correction(result_id=result_id)
        db.add(correction)
    correction.content = data.content
    db.commit()
    db.refresh(correction)
    return correction
