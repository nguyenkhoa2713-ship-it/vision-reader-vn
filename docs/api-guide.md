# API guide - phần tích hợp

Tất cả endpoint dưới đây đều cần `Authorization: Bearer <access_token>`, trừ `/health` và các endpoint được mô tả công khai trong backend hiện tại.

| Method | Endpoint | Mục đích |
|---|---|---|
| POST | `/plate/validate` | JSON `{ "plate": "30A12345" }`; trả biển chuẩn hóa, định dạng và mã đầu biển. |
| POST | `/plate/recognize?include_crop=true` | Multipart `file`; trả danh sách biển, bbox, confidence và crop tùy chọn. |
| POST | `/ocr/extract` | JSON `{ "job_id": 123, "doc_type": "invoice" }`; `doc_type`: `invoice`, `receipt`, `vehicle_registration`, `cccd`. |
| GET | `/jobs/{id}/export?format=csv` | Hỗ trợ `txt`, `docx`, `csv`, `xlsx`, `pdf`. Job phải `done`. |
| GET | `/parking/dashboard` | Dashboard số liệu trong ngày; chỉ admin. |

Các endpoint nền tảng hiện có được mô tả trong `backend/README.md` và tài liệu OpenAPI tại `/docs` khi server đang chạy.
