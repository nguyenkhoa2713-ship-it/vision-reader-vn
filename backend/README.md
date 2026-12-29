# Backend

Lần đầu: chép `.env.example` thành `.env` rồi điền `JWT_SECRET`.

Chạy: `docker compose up --build`

Nếu máy đã có PostgreSQL hoặc Redis, cổng 5432/6379 có thể bị trùng: đổi số bên trái trong `ports`.

- Kiểm tra: http://localhost:8000/health
- Tài liệu API: http://localhost:8000/docs
- Test: `docker compose run --rm api pytest`
- Thử worker: `docker compose exec worker python -c "from app.core.celery_app import ping; print(ping.delay().get(timeout=10))"`

Mỗi chức năng nằm trong `app/modules/<tên>/`.

## Cơ sở dữ liệu

Migration tự chạy khi `docker compose up`. Khi sửa `app/core/models.py`:

1. `docker compose run --rm api alembic revision --autogenerate -m "mo ta"`
2. Đọc lại file mới trong `migrations/versions/`, rồi chạy `docker compose up --build`.

## Đăng nhập và phân quyền

Thử ở http://localhost:8000/docs: `register` → `login` → bấm **Authorize**, dán `access_token`.

API cần đăng nhập dùng `Depends(get_current_user)`, API admin dùng `Depends(require_admin)`
(trong `app/modules/auth/deps.py`). Truy vấn của người dùng phải lọc theo `user_id`.

Cấp quyền admin:
`docker compose exec db psql -U app -d app -c "UPDATE users SET role='admin' WHERE email='ban@example.com'"`
