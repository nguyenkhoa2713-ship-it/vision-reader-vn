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

## Tải file

| API | Việc làm |
| --- | --- |
| `POST /files` | Gửi `multipart/form-data`, trường `file`. Trả về `id`, `original_name`, `type`, `size`, `created_at` |
| `GET /files/{id}/content` | Tải lại file gốc. Chỉ chủ file xem được, người khác nhận 404 |

Cả hai cần đăng nhập. Thử ở http://localhost:8000/docs, bấm **Authorize** trước.

| Mã lỗi | HTTP | Khi nào |
| --- | --- | --- |
| `UNSUPPORTED_TYPE` | 415 | Không phải JPG, PNG, PDF (xét nội dung, không xét đuôi) |
| `FILE_TOO_LARGE`, `HTTP_413` | 413 | Quá 10 MB |
| `TOO_MANY_PAGES` | 400 | PDF quá 20 trang |
| `IMAGE_TOO_LARGE` | 400 | Ảnh quá 50 triệu điểm ảnh |
| `PDF_ENCRYPTED` | 400 | PDF có mật khẩu hoặc bị mã hóa |
| `CORRUPT_FILE`, `EMPTY_FILE` | 400 | File hỏng hoặc rỗng |

File nằm trong thư mục `uploads/` với tên ngẫu nhiên, bảng `files` lưu đường dẫn.
Đổi giới hạn bằng biến `MAX_UPLOAD_MB`, `MAX_PDF_PAGES` (khai trong `environment` của `docker-compose.yml`).
Khi chuyển sang thư mục code mới, nhớ chép `uploads/` theo, vì database vẫn giữ bản ghi cũ.
