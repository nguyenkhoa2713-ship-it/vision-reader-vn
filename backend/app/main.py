import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.core.config import settings
from app.core.db import engine
from app.core.errors import error_response, register_error_handling
from app.core.limits import LimitBodySize
from app.core.redis import redis_client
from app.modules.admin.router import router as admin_router
from app.modules.ai.router import router as ai_router
from app.modules.auth.api_keys import router as api_keys_router
from app.modules.auth.router import router as auth_router
from app.modules.auth.webhooks import router as webhooks_router
from app.modules.files.router import router as files_router
from app.modules.jobs.router import router as jobs_router
from app.modules.ocr.router import router as ocr_router
from app.modules.parking.router import router as parking_router
from app.modules.plate.router import router as plate_router
from app.modules.results.router import router as results_router

logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("app")
logger.setLevel(logging.INFO)
app = FastAPI(title="Nền tảng đọc hiểu hình ảnh tiếng Việt")
app.add_middleware(LimitBodySize)  # thêm trước để lỗi 413 vẫn có request_id
register_error_handling(app)
app.add_middleware(  # thêm sau cùng để bọc ngoài, lỗi cũng có header CORS
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.allowed_origins.split(",") if o.strip()],
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["X-Request-ID", "Content-Disposition"],
)

for router in (auth_router, files_router, jobs_router, results_router, ocr_router, plate_router, admin_router,
               parking_router, ai_router, api_keys_router, webhooks_router):
    app.include_router(router)


@app.get("/health")
def health(request: Request):
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        redis_client.ping()
    except Exception:
        logger.exception("health check failed, request_id=%s", request.state.request_id)
        return error_response(request, 503, "SERVICE_UNAVAILABLE")
    return {"status": "ok"}
