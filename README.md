# Nền tảng đọc hiểu hình ảnh tiếng Việt

Dự án sinh viên: nhận ảnh, PDF, video hoặc nét vẽ, trả ra văn bản và dữ liệu dùng được ngay. Có web, app Android và API. Các model chạy trên máy chủ của bạn.

## Chức năng

| Chức năng | Cách làm | Giới hạn |
|---|---|---|
| Đọc chữ in, tiếng Anh, chữ viết tay, chữ số | Tesseract, VietOCR, CNN | Chữ in đôi lúc sai dấu; chữ viết tay còn thử nghiệm |
| Đọc biển số xe | YOLO, luật định dạng | Cần đối chiếu với ảnh |
| Trích xuất hóa đơn, phiếu thu, đăng ký xe, CCCD | Tự nhận loại theo từ khóa (hoặc tự chọn), regex trên kết quả OCR | Có thể nhận sai loại; phải đối chiếu, không phải xác minh pháp lý |
| Đọc thành tiếng (web, app) | Giọng đọc có sẵn của trình duyệt hoặc điện thoại | Máy cần có giọng tiếng Việt |
| Đọc bảng có kẻ khung | OpenCV nắn bảng, Tesseract đọc từng ô | Chưa xử lý ô gộp và bảng không kẻ khung |
| Hỏi đáp, dịch Việt/Anh | Ollama (mặc định `qwen3.5:4b`) | Tài liệu dài: hỏi đáp chỉ đọc đoạn đầu và đoạn liên quan; bản dịch cần đối chiếu |
| Tóm tắt | Hóa đơn: lấy các dòng chính. Văn bản khác: model chọn dòng, app chép nguyên văn | Là trích lại câu gốc, không viết lại; có thể bỏ sót ý |
| Tìm con dấu đỏ, xanh | Màu và hình dạng | Logo có thể bị nhận nhầm; không xác định thật giả |
| Tìm chữ ký | [Conditional-DETR của Tech4Humans](https://huggingface.co/tech4humans/conditional-detr-50-signature-detector) (Apache 2.0) | Có thể nhận nhầm tên viết tay; không xác minh của ai |
| Lịch sử, sửa kết quả, xuất TXT/DOCX/CSV/XLSX/PDF | | |
| Bãi xe | Vào/ra, tính phí, vé tháng, chặn biển, sức chứa | Chỉ admin |
| API Key, webhook | Xem [backend/README.md](backend/README.md) | Webhook chỉ gửi mã công việc và trạng thái |

Chưa làm: công thức toán, camera IP, giao diện đổi phiên bản model, thông báo đẩy.

## Kiến trúc

```
Web (React) / Mobile (React Native, Expo)
        |
     FastAPI  ---- PostgreSQL
        |
   Redis + Celery
        |
  Worker chạy model
```

Mật khẩu băm bằng bcrypt, đăng nhập bằng JWT.

## Chạy nhanh

### Backend

```bash
cd backend
cp .env.example .env
# Điền JWT_SECRET tối thiểu 32 ký tự vào backend/.env
docker compose up --build
```

API: http://localhost:8000/docs

Lần build đầu phải tải model nên lâu. Hỏi đáp và dịch cần cài [Ollama](https://ollama.com) trên máy chủ, rồi chạy `ollama pull qwen3.5:4b`. Nên chạy thêm `ollama pull bge-m3` để hỏi đáp tài liệu dài tìm đoạn theo nghĩa (chưa tải thì tìm theo từ khóa).

### Web

```bash
cd web
cp .env.example .env
npm ci
npm run dev
```

Mặc định web gọi `http://localhost:8000`. Nếu khác, chỉnh `VITE_API_URL` trong `web/.env`.

### App Android

Xem [mobile/README.md](mobile/README.md).

### Sau khi kéo mã mới

```bash
cd backend && docker compose restart
```

## Lưu ý khi demo

- Tải ảnh rõ, thẳng; so lại số tiền và mã với ảnh gốc.
- Tìm chữ ký: dùng giấy chỉ có một chữ ký, không có tên viết tay bên cạnh.
- Mở app Ollama trước khi thử hỏi đáp, tóm tắt, dịch.

## Tài liệu

- [docs/thiet-ke-ban-dau.md](docs/thiet-ke-ban-dau.md): mục tiêu, thuật toán, dữ liệu, lộ trình dự kiến.
- [docs/merged-development-plan.md](docs/merged-development-plan.md): phần đã tích hợp và phần còn là kế hoạch.
- [docs/api-guide.md](docs/api-guide.md), [docs/architecture.md](docs/architecture.md), [docs/deployment.md](docs/deployment.md), [docs/training-guide.md](docs/training-guide.md).
