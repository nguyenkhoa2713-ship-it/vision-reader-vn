from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.models import Correction, Result


def latest_corrections(db: Session, *job_ids: int) -> dict[int, str]:
    """{result_id: nội dung bản sửa mới nhất chưa bị từ chối}"""
    rows = db.execute(
        select(Correction.result_id, Correction.content)
        .join(Result, Result.id == Correction.result_id)
        .where(Result.job_id.in_(job_ids), Correction.review_status != "rejected")
        .order_by(Correction.id)
    )
    return {result_id: content for result_id, content in rows}
