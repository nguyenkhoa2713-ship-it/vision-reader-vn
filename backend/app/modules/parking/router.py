"""Bãi xe. Nhận biển gõ tay, hoặc result_id từ công việc đọc biển (ảnh P1, video P2)."""
import math
import re
from datetime import date, datetime, time, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Path, Query, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, computed_field, field_validator, model_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.core.errors import AppError
from app.core.models import Job, ParkingBlock, ParkingConfig, ParkingPass, ParkingSession, Result
from app.modules.auth.deps import require_admin
from app.modules.jobs.corrections import latest_corrections
from app.modules.jobs.schemas import LOW_CONFIDENCE
from app.modules.parking import photos

router = APIRouter(prefix="/parking", tags=["parking"], dependencies=[Depends(require_admin)])
DEFAULT = {"free_minutes": 10, "block_minutes": 240, "price_per_block": 5000}
VIETNAM = timezone(timedelta(hours=7))
PHOTO_WINDOW = timedelta(minutes=10)  # chỉ gắn ảnh ngay sau khi xe vào / ra
REPEAT = timedelta(seconds=60)  # bấm "xe ra" lại trong khoảng này không tạo lượt mới


class PlateIn(BaseModel):
    plate: str = Field(max_length=20)

    @field_validator("plate")
    @classmethod
    def clean(cls, value: str) -> str:
        value = re.sub(r"[^A-Z0-9]", "", value.upper())
        if not 5 <= len(value) <= 12:
            raise ValueError("biển số không hợp lệ")
        return value


class GateIn(BaseModel):
    plate: str | None = Field(None, max_length=20)
    result_id: int | None = Field(None, ge=1, le=2_147_483_647)

    @model_validator(mode="after")
    def one_source(self):
        if (self.plate is None) == (self.result_id is None):
            raise ValueError("gửi plate hoặc result_id")
        if self.plate is not None:
            self.plate = PlateIn(plate=self.plate).plate
        return self


def plate_of(db: Session, data: GateIn) -> str:
    """Ưu tiên bản người dùng đã sửa (P2); đọc chưa chắc mà chưa sửa thì không nhận."""
    if data.plate:
        return data.plate
    result = db.scalar(select(Result).join(Job, Job.id == Result.job_id)
                       .where(Result.id == data.result_id, Job.type == "plate"))
    if result is None:
        raise AppError(404, "RESULT_NOT_FOUND", "Không tìm thấy kết quả đọc biển")
    fix = latest_corrections(db, result.job_id).get(result.id)
    if fix is None and (result.confidence or 0) < LOW_CONFIDENCE:
        raise AppError(409, "LOW_CONFIDENCE", "Biển đọc chưa chắc, hãy sửa kết quả hoặc gõ biển")
    try:
        return PlateIn(plate=result.content if fix is None else fix).plate
    except ValueError:
        raise AppError(400, "INVALID_PLATE", "Biển số không hợp lệ")


class Config(BaseModel):
    free_minutes: int = Field(ge=0, le=1440)
    block_minutes: int = Field(ge=1, le=10_080)
    price_per_block: int = Field(ge=0, le=10_000_000)
    overnight_fee: int = Field(0, ge=0, le=10_000_000)
    daily_max: int = Field(0, ge=0, le=10_000_000)
    capacity: int | None = Field(None, ge=0, le=100_000)  # không gửi thì giữ số cũ


class BlockIn(PlateIn):
    reason: str = Field("", max_length=200)


class BlockOut(BaseModel):
    plate: str
    reason: str
    created_at: datetime


class Pass(PlateIn):
    owner: str = Field("", max_length=100)
    start_date: date
    end_date: date

    @model_validator(mode="after")
    def order(self):
        if self.end_date < self.start_date:
            raise ValueError("ngày hết hạn trước ngày bắt đầu")
        return self


def saved_sides(session_id: int) -> list[str]:
    return [side for side in photos.SIDES if photos.photo_path(session_id, side).is_file()]


class SessionOut(BaseModel):
    id: int
    plate: str
    time_in: datetime | None
    time_out: datetime | None
    fee: int | None
    result_in_id: int | None
    result_out_id: int | None

    @computed_field
    @property
    def photos(self) -> list[str]:
        return saved_sides(self.id)


def aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def config_of(db: Session) -> Config:
    row = db.get(ParkingConfig, 1)
    return Config.model_validate(row, from_attributes=True) if row else Config(**DEFAULT)


def billable_from(db: Session, plate: str, time_in: datetime) -> datetime:
    """Vào bãi lúc vé tháng còn hạn thì chỉ tính tiền từ khi vé hết hạn."""
    monthly = db.get(ParkingPass, plate)
    time_in = aware(time_in)
    if monthly is None or not monthly.start_date <= time_in.astimezone(VIETNAM).date() <= monthly.end_date:
        return time_in
    return datetime.combine(monthly.end_date + timedelta(days=1), time(), VIETNAM)


def fee_for(db: Session, plate: str, time_in: datetime, time_out: datetime) -> int:
    time_in = billable_from(db, plate, time_in)
    if time_in >= aware(time_out):
        return 0
    config = config_of(db)
    minutes = math.ceil((aware(time_out) - aware(time_in)).total_seconds() / 60)
    if minutes <= config.free_minutes:
        return 0

    def blocks(length: int) -> int:
        return math.ceil(length / config.block_minutes) * config.price_per_block

    if config.daily_max:  # mức trần áp cho từng 24 giờ, tính từ lúc bắt đầu tính tiền
        days, rest = divmod(minutes, 1440)
        fee = days * min(blocks(1440), config.daily_max) + min(blocks(rest), config.daily_max)
    else:
        fee = blocks(minutes)
    # phụ thu mỗi lần qua 0 giờ (giờ Việt Nam), không nằm trong mức trần
    nights = (aware(time_out).astimezone(VIETNAM).date() - time_in.astimezone(VIETNAM).date()).days
    return fee + nights * config.overnight_fee


def open_session(db: Session, plate: str) -> ParkingSession | None:
    return db.scalar(select(ParkingSession).where(
        ParkingSession.plate == plate, ParkingSession.time_out.is_(None)).with_for_update())


def open_count_of(db: Session) -> int:
    return db.scalar(select(func.count(ParkingSession.id)).where(ParkingSession.time_out.is_(None))) or 0


def already_in() -> AppError:
    return AppError(409, "ALREADY_PARKED", "Xe có biển này đang ở trong bãi")


@router.post("/entry", response_model=SessionOut, status_code=201)
def entry(data: GateIn, db: Session = Depends(get_db)):
    plate = plate_of(db, data)
    block = db.get(ParkingBlock, plate)
    if block:
        reason = f": {block.reason}" if block.reason else ""
        raise AppError(403, "PLATE_BLOCKED", f"Biển {plate} đang bị chặn{reason}")
    capacity = config_of(db).capacity
    if capacity:
        if db.get_bind().dialect.name == "postgresql":  # hai xe vào cùng lúc phải xếp hàng, không vượt chỗ
            db.execute(select(func.pg_advisory_xact_lock(func.hashtext("parking_capacity"))))
        if open_session(db, plate):
            raise already_in()
        if open_count_of(db) >= capacity:
            raise AppError(409, "PARKING_FULL", f"Bãi đã đầy ({capacity} chỗ)")
    session = ParkingSession(plate=plate, time_in=datetime.now(timezone.utc),
                             result_in_id=data.result_id)
    db.add(session)
    try:
        db.commit()
    except IntegrityError:
        raise already_in()
    return session


@router.post("/exit", response_model=SessionOut)
def leave(data: GateIn, db: Session = Depends(get_db)):
    """Không có lượt vào thì vẫn ghi lại (time_in trống) để xử lý tay."""
    plate = plate_of(db, data)
    if db.get_bind().dialect.name == "postgresql":  # hai lần bấm cùng lúc phải xếp hàng
        db.execute(select(func.pg_advisory_xact_lock(func.hashtext(plate))))
    now = datetime.now(timezone.utc)
    session = open_session(db, plate)
    if session is None:
        repeated = db.scalar(select(ParkingSession).where(
            ParkingSession.plate == plate, ParkingSession.time_out > now - REPEAT
        ).order_by(ParkingSession.id.desc()).limit(1))
        if repeated:
            return repeated
    if session:
        session.time_out, session.fee = now, fee_for(db, plate, session.time_in, now)
        session.result_out_id = data.result_id
    else:
        session = ParkingSession(plate=plate, time_out=now, result_out_id=data.result_id)
        db.add(session)
    db.commit()
    return session


@router.get("/sessions", response_model=list[SessionOut])
def sessions(state: Literal["open", "closed", "unmatched"] = "open",
             page: int = Query(1, ge=1, le=100_000), plate: str | None = Query(None, max_length=20),
             db: Session = Depends(get_db)):
    s = ParkingSession
    where = {"open": [s.time_out.is_(None)],
             "closed": [s.time_in.is_not(None), s.time_out.is_not(None)],
             "unmatched": [s.time_in.is_(None)]}[state]
    if plate:  # tìm đúng một biển, ví dụ để xem ảnh lúc vào trước khi cho xe ra
        where.append(s.plate == re.sub(r"[^A-Z0-9]", "", plate.upper()))
    photos.purge()
    return db.scalars(select(s).where(*where).order_by(s.id.desc()).limit(20).offset((page - 1) * 20)).all()


@router.patch("/sessions/{session_id}", response_model=SessionOut)
def fix_plate(data: PlateIn, session_id: int = Path(ge=1, le=2_147_483_647), db: Session = Depends(get_db)):
    """Sửa biển đọc sai. Lượt ra lẻ mà sửa đúng biển thì tự ghép với lượt vào."""
    session = db.scalar(select(ParkingSession).where(ParkingSession.id == session_id).with_for_update())
    if session is None:
        raise AppError(404, "SESSION_NOT_FOUND", "Không tìm thấy lượt gửi")
    if session.time_in is None:
        match = open_session(db, data.plate)
        if match and aware(match.time_in) <= aware(session.time_out):
            match.time_out = session.time_out
            match.result_out_id = session.result_out_id
            match.fee = fee_for(db, match.plate, match.time_in, match.time_out)
            old_id = session.id
            db.delete(session)
            db.commit()
            if photos.photo_path(old_id, "out").is_file():  # ảnh ra đi theo lượt đã ghép
                photos.photo_path(old_id, "out").replace(photos.photo_path(match.id, "out"))
            return match
    session.plate = data.plate
    try:
        db.commit()
    except IntegrityError:
        raise already_in()
    return session


@router.delete("/sessions/{session_id}", status_code=204)
def delete_unmatched(session_id: int = Path(ge=1, le=2_147_483_647), db: Session = Depends(get_db)):
    """Bỏ lượt ra lẻ không ghép được. Lượt có giờ vào không được xóa."""
    session = db.scalar(select(ParkingSession).where(ParkingSession.id == session_id).with_for_update())
    if session is None:
        raise AppError(404, "SESSION_NOT_FOUND", "Không tìm thấy lượt gửi")
    if session.time_in is not None:
        raise AppError(409, "NOT_UNMATCHED", "Chỉ xóa được lượt thiếu giờ vào")
    db.delete(session)
    db.commit()
    photos.delete(session_id)
    return Response(status_code=204)


@router.put("/sessions/{session_id}/photo/{side}", status_code=204)
def add_photo(file: UploadFile, side: Literal["in", "out"],
              session_id: int = Path(ge=1, le=2_147_483_647), db: Session = Depends(get_db)):
    session = db.get(ParkingSession, session_id)
    if session is None:
        raise AppError(404, "SESSION_NOT_FOUND", "Không tìm thấy lượt gửi")
    event = session.time_in if side == "in" else session.time_out
    if event is None or datetime.now(timezone.utc) - aware(event) > PHOTO_WINDOW:
        raise AppError(409, "PHOTO_CLOSED", "Chỉ gắn ảnh được ngay khi xe vào hoặc ra")
    limit = settings.max_upload_mb * 1024 * 1024
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise AppError(413, "FILE_TOO_LARGE", f"File tối đa {settings.max_upload_mb} MB")
    photos.purge()
    photos.save(session_id, side, data)
    return Response(status_code=204)


@router.get("/sessions/{session_id}/photo/{side}", response_class=FileResponse)
def get_photo(side: Literal["in", "out"], session_id: int = Path(ge=1, le=2_147_483_647)):
    photos.purge()
    path = photos.photo_path(session_id, side)
    if not path.is_file():
        raise AppError(404, "PHOTO_NOT_FOUND", "Không có ảnh hoặc ảnh đã quá hạn lưu")
    return FileResponse(path, media_type="image/jpeg",
                        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"})


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db)):
    """Tổng quan bãi xe từ các lượt đã ghi nhận."""
    now = datetime.now(timezone.utc)
    # "hôm nay" tính theo giờ Việt Nam (UTC+7), đổi về UTC để so với dữ liệu đã lưu
    local = now.astimezone(timezone(timedelta(hours=7)))
    day_start = local.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
    open_count = open_count_of(db)
    capacity = config_of(db).capacity or None
    unmatched_count = db.scalar(select(func.count(ParkingSession.id)).where(ParkingSession.time_in.is_(None))) or 0
    entries_today = db.scalar(select(func.count(ParkingSession.id)).where(ParkingSession.time_in >= day_start)) or 0
    exits_today = db.scalar(select(func.count(ParkingSession.id)).where(ParkingSession.time_out >= day_start)) or 0
    revenue_today = db.scalar(select(func.coalesce(func.sum(ParkingSession.fee), 0)).where(
        ParkingSession.time_out >= day_start, ParkingSession.time_in.is_not(None))) or 0
    return {
        "open_count": open_count,
        "unmatched_count": unmatched_count,
        "entries_today": entries_today,
        "exits_today": exits_today,
        "revenue_today": int(revenue_today),
        "capacity": capacity,
        "available_spaces": max(capacity - open_count, 0) if capacity else None,
        "capacity_note": f"Còn {max(capacity - open_count, 0)}/{capacity} chỗ" if capacity else "Chưa cấu hình sức chứa bãi xe",
    }


@router.get("/config", response_model=Config)
def get_config(db: Session = Depends(get_db)):
    return config_of(db)


@router.put("/config", response_model=Config)
def set_config(data: Config, db: Session = Depends(get_db)):
    if data.capacity is None:
        data.capacity = config_of(db).capacity or 0
    db.merge(ParkingConfig(id=1, **data.model_dump()))
    db.commit()
    return data


@router.get("/blocks", response_model=list[BlockOut])
def blocks(db: Session = Depends(get_db)):
    return db.scalars(select(ParkingBlock).order_by(ParkingBlock.created_at.desc(), ParkingBlock.plate)).all()


@router.put("/blocks", response_model=BlockOut)
def add_block(data: BlockIn, db: Session = Depends(get_db)):
    """Thêm biển vào danh sách chặn; biển đã có thì cập nhật lý do. Xe đang trong bãi vẫn ra được."""
    block = db.merge(ParkingBlock(plate=data.plate, reason=data.reason.strip()))
    db.commit()
    db.refresh(block)
    return block


@router.delete("/blocks/{plate}", status_code=204)
def remove_block(plate: str = Path(max_length=20), db: Session = Depends(get_db)):
    block = db.get(ParkingBlock, plate)
    if block is None:
        raise AppError(404, "BLOCK_NOT_FOUND", "Biển này không có trong danh sách chặn")
    db.delete(block)
    db.commit()
    return Response(status_code=204)


@router.get("/passes", response_model=list[Pass])
def passes(db: Session = Depends(get_db)):
    rows = db.scalars(select(ParkingPass).order_by(ParkingPass.end_date, ParkingPass.plate))
    return [Pass.model_validate(row, from_attributes=True) for row in rows]


@router.put("/passes", response_model=Pass)
def save_pass(data: Pass, db: Session = Depends(get_db)):
    """Đăng ký hoặc gia hạn: mỗi biển một vé."""
    db.merge(ParkingPass(**data.model_dump()))
    db.commit()
    return data


@router.delete("/passes/{plate}", status_code=204)
def remove_pass(plate: str = Path(max_length=20), db: Session = Depends(get_db)):
    monthly = db.get(ParkingPass, plate)
    if monthly is None:
        raise AppError(404, "PASS_NOT_FOUND", "Biển này chưa có vé tháng")
    db.delete(monthly)
    db.commit()
    return Response(status_code=204)
