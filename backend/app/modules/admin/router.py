from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Path, Query
from pydantic import BaseModel
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import AppError
from app.core.models import Correction, File, Job, Result, User
from app.modules.auth.deps import require_admin
from app.modules.files.router import send_file

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])
MAX_ID = 2_147_483_647
Page = Query(1, ge=1, le=100_000)
SIZE = 20


class UserPatch(BaseModel):
    status: Literal["active", "locked"] | None = None
    role: Literal["user", "admin"] | None = None


class Review(BaseModel):
    status: Literal["approved", "rejected"]


def user_out(user: User) -> dict:
    return {"id": user.id, "email": user.email, "role": user.role,
            "status": user.status, "created_at": user.created_at}


@router.get("/users")
def users(q: str = Query("", max_length=100), page: int = Page, db: Session = Depends(get_db)):
    where = [User.email.icontains(q, autoescape=True)] if q else []
    rows = db.scalars(select(User).where(*where).order_by(User.id).limit(SIZE).offset((page - 1) * SIZE))
    total = db.scalar(select(func.count(User.id)).where(*where))
    return {"total": total, "items": [user_out(u) for u in rows]}


@router.patch("/users/{user_id}")
def change_user(data: UserPatch, user_id: int = Path(ge=1, le=MAX_ID),
                admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if user_id == admin.id:
        raise AppError(400, "CANNOT_CHANGE_SELF", "Không thể tự khóa hoặc đổi vai trò của mình")
    user = db.get(User, user_id)
    if user is None:
        raise AppError(404, "USER_NOT_FOUND", "Không tìm thấy người dùng")
    user.status = data.status or user.status
    user.role = data.role or user.role
    db.commit()
    return user_out(user)


@router.get("/corrections")
def corrections(status: Literal["pending", "approved", "rejected"] = "pending",
                page: int = Page, db: Session = Depends(get_db)):
    rows = db.execute(
        select(Correction, Result.content).join(Result, Result.id == Correction.result_id)
        .where(Correction.review_status == status)
        .order_by(Correction.id).limit(SIZE).offset((page - 1) * SIZE))
    total = db.scalar(select(func.count(Correction.id)).where(Correction.review_status == status))
    return {"total": total, "items": [
        {"id": c.id, "result_id": c.result_id, "original": original, "content": c.content,
         "review_status": c.review_status, "created_at": c.created_at}
        for c, original in rows]}


@router.get("/corrections/{correction_id}/file")
def correction_file(correction_id: int = Path(ge=1, le=MAX_ID), db: Session = Depends(get_db)):
    """Admin chỉ xem được file gắn với một bản sửa."""
    record = db.scalar(
        select(File).join(Job, Job.file_id == File.id).join(Result, Result.job_id == Job.id)
        .join(Correction, Correction.result_id == Result.id).where(Correction.id == correction_id))
    if record is None:
        raise AppError(404, "FILE_NOT_FOUND", "Không tìm thấy file")
    return send_file(record)


@router.post("/corrections/{correction_id}/review")
def review(data: Review, correction_id: int = Path(ge=1, le=MAX_ID),
           admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    changed = db.execute(
        update(Correction)
        .where(Correction.id == correction_id, Correction.review_status == "pending")
        .values(review_status=data.status, reviewer_id=admin.id,
                reviewed_at=datetime.now(timezone.utc)))
    if changed.rowcount != 1:
        raise AppError(409, "NOT_PENDING", "Bản sửa không tồn tại hoặc đã duyệt")
    db.commit()
    return {"id": correction_id, "review_status": data.status}


@router.get("/stats")
def stats(db: Session = Depends(get_db)):
    def count_by(column):
        return dict(db.execute(select(column, func.count()).group_by(column)).all())

    return {"users": db.scalar(select(func.count(User.id))), "jobs_by_status": count_by(Job.status),
            "jobs_by_type": count_by(Job.type), "corrections": count_by(Correction.review_status)}


@router.get("/errors")
def errors(page: int = Page, db: Session = Depends(get_db)):
    rows = db.scalars(select(Job).where(Job.status == "failed")
                      .order_by(Job.updated_at.desc()).limit(SIZE).offset((page - 1) * SIZE))
    return [{"job_id": j.id, "user_id": j.user_id, "type": j.type,
             "error_code": j.error_code, "updated_at": j.updated_at} for j in rows]
