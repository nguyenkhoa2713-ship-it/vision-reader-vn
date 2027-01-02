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

Đăng nhập sai 5 lần thì cặp email + IP đó bị chặn 5 phút; một IP sai 20 lần (nhiều email) cũng bị chặn. Nếu chạy sau reverse proxy, thêm
`--forwarded-allow-ips=<IP của proxy>` vào lệnh uvicorn, nếu không mọi người dùng chung một IP.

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

## Công việc và lịch sử

| API | Việc làm |
| --- | --- |
| `POST /jobs` `{file_id, type: digit\|ocr\|plate}` | Tạo việc. Gửi trùng khi đang chạy thì trả lại việc cũ (200) |
| `GET /jobs/{id}` | Xem trạng thái và kết quả. Giao diện gọi lại mỗi 1–2 giây đến khi `done`, `failed`, `cancelled` |
| `POST /jobs/{id}/cancel`, `/retry` | Hủy, chạy lại |
| `GET /results?type=&status=&q=&date_from=&date_to=&page=&page_size=` | Lịch sử của mình |
| `DELETE /results/{id}` | `id` là mã công việc. Xóa cả file nếu không còn việc nào dùng |
| `POST /ocr/digit` | Đoán chữ số, khách dùng được |

## Model

- Ghép giao diện bằng kết quả giả: `MODEL_MODE=fake docker compose up --build`
- Chữ in: Tesseract `vie+eng`, cài sẵn trong Docker.
- Chữ số: CNN có sẵn ở `models/digit_cnn_v2.onnx` (test MNIST 99,51%), không cần train. Độ tin cậy dưới 0.9 thì cảnh báo.
  Ảnh chụp giấy: job `digit` tách từng số, mỗi dòng là một kết quả. Viết các số cách nhau, không chạm nhau.
- Web cho chọn tối đa 30 tệp một lần, xử lý lần lượt.
- Biển số: YOLOv9 tìm biển, PaddleOCR đọc chữ (đúng 24/30 biển sưu tầm). Lần chạy đầu cần mạng để tải model.
  Đọc sai định dạng thì `confidence` là `null`, bãi xe yêu cầu sửa tay. `confidence` là điểm đọc chữ,
  không phải xác suất đúng biển. `bbox` `[x, y, rộng, cao]` tính theo ảnh gốc đã xoay theo EXIF.

## Bổ sung ở bước 9

**Trước khi chạy:** tạo file `.env` cạnh `docker-compose.yml` có dòng `JWT_SECRET=...` (ít nhất 32 ký tự).
Tạo chuỗi ngẫu nhiên: `python -c "import secrets; print(secrets.token_urlsafe(48))"`

- CORS: khai địa chỉ giao diện web trong `ALLOWED_ORIGINS`.
- Log: mỗi yêu cầu một dòng (phương thức, đường dẫn, mã, thời gian, `request_id`). Xem bằng `docker compose logs -f api`.
- Refresh token: `login` trả thêm `refresh_token` (hạn 7 ngày). Khi nhận 401, gọi `POST /auth/refresh` rồi thử lại.
  Mỗi token chỉ dùng một lần, giao diện phải lưu token mới và không gọi refresh song song.
- Sửa kết quả: `POST /results/{id}/corrections` `{content}`, `id` là `results[].id` của công việc.
- Xuất văn bản: `GET /jobs/{id}/export?format=txt|docx`. Giao diện gọi bằng `fetch` kèm token rồi tải blob.

Test trên PostgreSQL (database test bị **xóa sạch** mỗi lần chạy):

    docker compose exec db createdb -U app app_test
    docker compose run --rm -e TEST_DATABASE_URL=postgresql+psycopg://app:app@db:5432/app_test api pytest

CI nằm ở `.github/workflows/test.yml` tại **gốc repo** (ngoài `backend/`), chạy các lệnh trong `backend/`.

## Admin, video, duyệt bản sửa

| API | Việc làm |
| --- | --- |
| `POST /results/{result_id}/corrections` `{content}` | Gửi bản sửa. `result_id` là `results[].id`, không phải mã công việc |
| `GET /admin/users`, `PATCH /admin/users/{id}` | Xem, khóa, gán vai trò (không áp dụng cho chính mình) |
| `GET /admin/corrections`, `POST .../{id}/review`, `GET .../{id}/file` | Duyệt bản sửa |
| `GET /admin/stats`, `GET /admin/errors` | Thống kê, việc bị lỗi |
| `POST /files/video` | MP4/MOV, tối đa 50 MB và 60 giây, sau đó `POST /jobs` với `type: plate` |

Video được lấy mẫu vài giây một khung, nên xe chạy nhanh có thể bị bỏ sót.

## P3: bãi xe (chỉ admin)

| API | Việc làm |
| --- | --- |
| `POST /parking/entry`, `/parking/exit` `{plate}` | Ghi xe vào, xe ra và tính phí |
| `GET /parking/sessions?state=open\|closed\|unmatched` | Đang gửi, đã ra, cần xử lý tay |
| `PATCH /parking/sessions/{id}` `{plate}` | Sửa biển đọc sai, tự ghép lượt ra lẻ |
| `DELETE /parking/sessions/{id}` | Xóa lượt ra lẻ không ghép được |
| `PUT/GET /parking/sessions/{id}/photo/{in\|out}` | Ảnh lúc vào, lúc ra: chỉ gắn được trong 10 phút, giữ 30 ngày |
| `GET/PUT /parking/blocks`, `DELETE /parking/blocks/{plate}` | Danh sách chặn: biển bị chặn không vào được, xe đang gửi vẫn ra được |
| `GET/PUT /parking/passes`, `DELETE /parking/passes/{plate}` | Vé tháng: vào lúc còn hạn thì chỉ tính tiền từ khi vé hết hạn |
| `GET/PUT /parking/config` | Phút miễn phí, số phút mỗi block, giá mỗi block, phụ thu qua đêm, mức tối đa mỗi 24 giờ |

`entry`, `exit` nhận `{plate}` hoặc `{result_id}` (là `results[].id` của việc đọc biển, ảnh hoặc video).
Nếu đã sửa kết quả thì dùng bản sửa. Độ tin cậy dưới 0.6 mà chưa sửa thì trả `LOW_CONFIDENCE`.

Giá mặc định (10 phút miễn phí, 5.000đ mỗi 4 giờ) chỉ là số ví dụ.

## Chức năng tích hợp bổ sung

- `POST /plate/validate`: kiểm tra/chuẩn hóa chuỗi biển số Việt Nam.
- `POST /plate/recognize`: nhận ảnh JPG/PNG, trả biển số + bbox + confidence; cần đăng nhập và model YOLO/RapidOCR.
- `POST /ocr/extract`: nhận `{job_id, doc_type}` với `doc_type` là `invoice`, `receipt`, `vehicle_registration`, `cccd`; chỉ chạy trên job OCR đã hoàn tất và lưu kết quả vào `results.structured_json`.
- `GET /jobs/{id}/export?format=txt|docx|csv|xlsx|pdf`: xuất mọi job đã hoàn tất.
- `GET /parking/dashboard`: thống kê lượt xe và doanh thu ngày (admin).

Migration `0007` bổ sung `results.structured_json`. Dockerfile cài font DejaVu để xuất PDF tiếng Việt.

## Sức chứa bãi xe

`PUT /parking/config` nhận thêm `capacity` (số chỗ, 0 là không giới hạn). Đầy thì `entry` trả `PARKING_FULL`; xe vẫn ra được. `GET /parking/dashboard` trả `capacity` và `available_spaces`.

## API Key và webhook

Tạo trên web: Tài khoản → API Key, hoặc trong app: Cài đặt → API Key. Mỗi tài khoản tối đa 5 khóa; đổi mật khẩu thì khóa và webhook bị xóa.

Gửi khóa trong header `X-API-Key`, chỉ dùng được cho `POST /files`, `POST /jobs`, `GET /jobs/{id}`, `GET /jobs/{id}/export`.

```bash
curl -H "X-API-Key: $KEY" -F "file=@anh.png" http://localhost:8000/files
curl -H "X-API-Key: $KEY" -H "Content-Type: application/json" -d '{"file_id":1,"type":"ocr"}' http://localhost:8000/jobs
```

Webhook: khi công việc xong hoặc lỗi, máy chủ gửi `{"event":"job.done","job_id":1}` (hoặc `job.failed`) tới địa chỉ `https` công khai đã đăng ký. Bên nhận kiểm tra header `X-Signature` = `sha256=` + HMAC-SHA256 của nguyên phần thân, khóa là mã bí mật hiện lúc đăng ký. Bên nhận lỗi thì thử lại tối đa 3 lần.
