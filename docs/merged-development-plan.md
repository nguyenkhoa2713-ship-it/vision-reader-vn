# Kế hoạch tích hợp chức năng - Vision Reader


## 1. Kiến trúc hiện tại

- **Web:** React + TypeScript + Vite.
- **API:** FastAPI / Python.
- **Xử lý nền:** Celery + Redis.
- **Cơ sở dữ liệu:** PostgreSQL qua SQLAlchemy và Alembic.
- **Nhận dạng:** OCR chữ in tiếng Việt/Anh, chữ viết tay, chữ số và biển số.
- **Bãi xe:** ghi nhận xe vào/ra, lịch sử lượt gửi, cấu hình biểu phí cơ bản.
- **Quản trị:** tài khoản, duyệt bản sửa, thống kê và lỗi xử lý.

## 2. Phần đã tích hợp trong gói này

| Hạng mục | Tích hợp trong mã nguồn | Ghi chú |
|---|---|---|
| Kiểm tra biển số | `POST /plate/validate` | Chuẩn hóa và kiểm tra định dạng theo `rules.py`; cần đăng nhập. |
| Nhận dạng biển số nhanh | `POST /plate/recognize` | Nhận JPG/PNG, trả bbox, confidence và crop tùy chọn; cần model YOLO/RapidOCR sẵn sàng. |
| OCR giấy tờ có cấu trúc | `POST /ocr/extract` | Trích xuất heuristic cho hóa đơn, phiếu thu, đăng ký xe, CCCD từ job OCR đã xong. |
| Lưu kết quả JSON | `results.structured_json` | Migration mới `0007`. |
| Xuất báo cáo | `GET /jobs/{id}/export?format=...` | TXT, DOCX, CSV, XLSX, PDF; mở cho mọi loại job đã hoàn tất. |
| Dashboard bãi xe | `GET /parking/dashboard` | Số xe đang gửi, lượt vào/ra, lượt thiếu cặp và doanh thu ngày. Chưa có sức chứa nên trả `capacity: null`. |
| Giao diện web | `PlateQuick.tsx`, `Extract.tsx`, `Parking.tsx`, `Admin.tsx` | Điều hướng theo vai trò; Admin/Parking chỉ xuất hiện với tài khoản admin. |
| Sửa lỗi cấu hình model | `backend/models/digit_cnn_v2.json` | Đường dẫn metadata được đồng bộ với tệp `.onnx`. |

**Lưu ý về độ tin cậy:** trích xuất giấy tờ hiện dùng regex/từ khóa offline. Kết quả là gợi ý từ văn bản OCR, không phải xác minh pháp lý hay xác thực giấy tờ; cần người dùng kiểm tra, đặc biệt với thông tin CCCD và đăng ký xe.

## 3. Các chức năng vẫn là hạng mục phát triển tiếp theo

Các nội dung sau có trong đề xuất PDF nhưng không có đủ mã triển khai/khóa truy cập/dữ liệu để bật an toàn trong gói này. Chúng được giữ trong kế hoạch, không đánh dấu là đã hoàn thành:

1. Bãi xe nâng cao: whitelist/blacklist, vé tháng, tính phí qua đêm/bậc thang/trần ngày, ảnh chứng cứ vào-ra, camera RTSP/IP và tracking nhiều khung hình.
2. Tích hợp bên ngoài: API Key theo scope, Webhook HMAC, email/Telegram, retry/backoff và bảo vệ SSRF.
3. Model Registry đầy đủ: đăng ký model, checksum, metrics CER/WER/latency, activate/rollback và giám sát hàng đợi Celery.
4. Active Learning: xuất ảnh + nhãn từ bản sửa được duyệt, benchmark và fine-tune model biển số/chữ viết tay.
5. Mobile Flutter, camera cầm tay, notebooks phân tích lỗi và triển khai production Nginx/HTTPS/backup.

## 4. Cấu trúc tệp chính sau tích hợp

```text
backend/
  app/modules/plate/router.py          # API validate / recognize
  app/modules/ocr/extractor.py         # trích xuất trường offline
  app/modules/ocr/router.py            # POST /ocr/extract
  app/modules/jobs/export.py           # TXT/DOCX/CSV/XLSX/PDF
  app/modules/parking/router.py        # dashboard bãi xe
  migrations/versions/0007_*.py        # structured_json
web/src/
  PlateQuick.tsx
  Extract.tsx
  Parking.tsx
  Admin.tsx
docs/
  merged-development-plan.md
  api-guide.md
  architecture.md
  deployment.md
  training-guide.md
mobile/                               # giữ chỗ cho ứng dụng Flutter
notebooks/                            # giữ chỗ cho thực nghiệm
```

## 5. Thứ tự triển khai đề xuất còn lại

- **Đợt A:** hoàn thiện test API và UI cho phần đã tích hợp; chạy migration `0007`; kiểm tra build web.
- **Đợt B:** triển khai whitelist/blacklist, pricing nâng cao, evidence và quản lý camera.
- **Đợt C:** tích hợp API Key/Webhook/notification với kiểm thử bảo mật.
- **Đợt D:** hoàn thiện Model Registry, dataset export, benchmark và quy trình train/rollback.
- **Đợt E:** mobile, CI frontend, Nginx/HTTPS, sao lưu và phục hồi production.
