# Kiến trúc hệ thống

```text
React Web / Flutter (định hướng)
          |
          v
       FastAPI -------------- PostgreSQL
          |                       |
          +---- Redis <---- Celery Worker
                                  |
                           OCR / YOLO / OCR plate
```

Web gọi REST API bằng JWT access token; refresh token được xoay vòng. FastAPI lưu metadata, tệp tải lên nằm trong `uploads/`; Celery xử lý tác vụ nặng bất đồng bộ và Redis làm broker/backend. PostgreSQL lưu người dùng, tệp, job, kết quả, bản sửa, phiên đăng nhập và lượt xe.

API biển số nhanh và trích xuất trường giấy tờ bổ sung các luồng thao tác trực tiếp. `results.structured_json` lưu kết quả trích xuất vào kết quả đầu tiên của job tương ứng.
