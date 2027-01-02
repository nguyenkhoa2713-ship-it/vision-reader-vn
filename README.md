# Nền tảng đọc hiểu hình ảnh tiếng Việt

Dự án sinh viên: nhận ảnh, PDF, video hoặc nét vẽ, rồi trả ra văn bản và dữ liệu dùng được ngay (chữ số, chữ in, chữ viết tay, biển số xe, tài liệu).

> Trạng thái: các chức năng ở mục "Đã làm được" bên dưới đã chạy được. Mục 1 đến 6 là mục tiêu và thiết kế ban đầu, có chỗ khác với bản đang chạy. Cách chạy: xem [mục Chạy nhanh](#chạy-nhanh).

## Đã làm được

| Chức năng | Cách làm | Giới hạn |
|---|---|---|
| Đọc chữ in, chữ viết tay, chữ số; đọc biển số; trích xuất giấy tờ; lịch sử; xuất tệp | Tesseract, VietOCR, YOLO, regex | Chữ viết tay còn thử nghiệm, hay sai dấu |
| Hỏi đáp, tóm tắt, dịch Việt/Anh | Ollama chạy tại máy (mặc định `qwen3.5:4b`) | Tài liệu dài: tóm tắt và dịch đi lần lượt từng phần, hỏi đáp chỉ đọc đoạn đầu và các đoạn liên quan; bản dịch cần đối chiếu |
| Đọc bảng có kẻ khung | OpenCV nắn bảng, Tesseract đọc từng ô | Chưa xử lý ô gộp và bảng không kẻ khung |
| Tìm con dấu đỏ, xanh | Màu và hình dạng | Logo có thể bị nhận nhầm; không xác định thật giả |
| Tìm chữ ký | [Conditional-DETR của Tech4Humans](https://huggingface.co/tech4humans/conditional-detr-50-signature-detector) (Apache 2.0) | Có thể nhận nhầm tên viết tay; không xác minh của ai |
| Bãi xe | Vào/ra, tính phí, vé tháng, chặn biển, sức chứa | Chỉ admin |
| API Key, webhook | Xem `backend/README.md` | Webhook chỉ gửi mã công việc và trạng thái |
| Thông báo đọc xong | Dòng báo trong app | Chưa có thông báo đẩy |

Dịch, đọc bảng, tìm con dấu, chữ ký, quản lý API Key và webhook hiện chỉ có trên app (mobile), web chưa có.

Chưa làm: công thức toán, camera IP, giao diện đổi phiên bản model.

## 1. Chức năng

### Lõi
- **Chữ số viết tay:** vẽ hoặc tải ảnh, hiện kết quả và xác suất.
- **Trích xuất văn bản:** đọc chữ tiếng Việt, sắp đúng thứ tự, sao chép, xuất TXT/DOCX.
- **Biển số xe:** tìm và đọc biển (cả biển 2 dòng), kiểm tra định dạng, lưu ảnh cắt và thời gian.
- **Đầu vào:** ảnh, PDF, video, camera, vẽ tay; kiểm tra định dạng và dung lượng.

### Hệ thống
- **Tài khoản và phân quyền:** đăng ký, đăng nhập, đổi mật khẩu; admin khóa/mở tài khoản, gán vai trò.
- **Hàng đợi:** xử lý nền, xem tiến độ, hủy, chạy lại khi lỗi.
- **Lịch sử:** xem, tìm kiếm, lọc, xóa.
- **Mobile:** đăng nhập, chụp, tải lên, xem và chia sẻ kết quả.
- **Hỏi đáp tài liệu:** hỏi, tóm tắt, chỉ ra đoạn làm căn cứ.
- **Sửa và train lại:** người dùng sửa, admin duyệt, so sánh và đổi phiên bản model.
- **Quản trị:** thống kê lượt dùng, lỗi, độ chính xác.

### Nâng cao
- Chữ viết tay tiếng Việt.
- Nhận dạng bảng biểu, công thức.
- Phát hiện con dấu, chữ ký (chỉ tìm vị trí, không xác thực thật giả).
- Phân loại tài liệu và bóc trường hóa đơn (ngày, tổng tiền, mã số thuế).
- Dịch và đọc thành tiếng.
- Tính phí bãi xe theo giờ vào ra.

## 2. Thuật toán và model

| Việc | Lựa chọn |
|---|---|
| Phân tích dữ liệu | Phân bố lớp, ảnh mẫu, PCA, t-SNE |
| Tiền xử lý | Ảnh xám, Gaussian/median blur, CLAHE, Otsu, chỉnh nghiêng, biến đổi phối cảnh |
| Tăng cường dữ liệu | Xoay, dịch, co giãn, làm mờ, đổi độ sáng |
| Chữ số | KNN, SVM (so sánh), CNN (chính) |
| Tìm dòng chữ | DBNet (PaddleOCR) |
| Đọc chữ in, viết tay | VietOCR, fine-tune cho chữ viết tay |
| Biển số | YOLO + NMS, OCR hoặc CRNN + CTC, luật định dạng |
| Video | ByteTrack, bỏ phiếu qua nhiều khung hình |
| Bảng, công thức | PP-Structure, pix2tex |
| Con dấu, chữ ký | YOLO |
| Phân loại, bóc trường | PhoBERT hoặc LayoutXLM |
| Hỏi đáp | RAG: chia đoạn, embedding, truy hồi, mô hình ngôn ngữ |
| Dịch, đọc thành tiếng | API dịch và TTS |
| Đánh giá | Accuracy, confusion matrix, precision, recall, mAP, CER, WER, thời gian xử lý |

## 3. Dữ liệu

- MNIST: chữ số. Tham khảo [notebook của Chris Deotte](https://www.kaggle.com/code/cdeotte/25-million-images-0-99757-mnist).
- VinText: chữ tiếng Việt trong ảnh.
- UIT-HWDB: chữ viết tay tiếng Việt.
- MC-OCR 2021: hóa đơn tiếng Việt.
- Biển số, con dấu, chữ ký: tìm bộ công khai hoặc tự gán nhãn.

## 4. Kiến trúc

```
Web (React) / Mobile (React Native, Expo)
        |
     FastAPI  ---- PostgreSQL
        |
   Redis + Celery
        |
  Worker chạy model
```

**Bảo mật cơ bản:** băm mật khẩu bằng bcrypt, xác thực JWT.

**Bảng chính:** `users`, `jobs`, `results`, `corrections`, `model_versions`, `parking_sessions`.

## 5. Lộ trình (ước lượng, làm bán thời gian)

| Giai đoạn | Nội dung | Thời gian |
|---|---|---|
| 1 | Ba chức năng lõi, web | 10–12 tuần |
| 2 | Phân quyền, lịch sử, hàng đợi | 4 tuần |
| 3 | Mobile | 3–4 tuần |
| 4 | Hỏi đáp, train lại, quản trị | 5 tuần |
| 5 | Chức năng nâng cao | 3–5 tháng |

Tổng khoảng 9–11 tháng nếu làm một mình. Mỗi giai đoạn phải chạy được trước khi sang giai đoạn sau.

## 6. Cấu trúc thư mục dự kiến

```
backend/    API, worker
web/        React
mobile/     React Native (Expo)
models/     mã train và đánh giá
notebooks/  phân tích dữ liệu
docs/       use case, thiết kế CSDL
```

## 7. Phần tích hợp thêm

- Giữ lại mã nguồn, model ONNX, migration, test, CI và giao diện gốc.
- Bổ sung API nhận dạng/kiểm tra biển số nhanh.
- Bổ sung trích xuất trường dữ liệu offline cho hóa đơn, phiếu thu, đăng ký xe và CCCD.
- Bổ sung lưu JSON có cấu trúc và hỗ trợ xuất TXT/DOCX/CSV/XLSX/PDF.
- Bổ sung dashboard bãi xe và trang web Biển số, Trích xuất, Bãi xe, Quản trị.
- Giữ PDF kiểm tra ban đầu cùng kế hoạch phát triển trong `docs/`.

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

### Tài liệu

- `docs/merged-development-plan.md`: đối chiếu nội dung đã tích hợp và phần còn là kế hoạch.
- `docs/api-guide.md`: các API mới.
- `docs/architecture.md`: kiến trúc.
- `docs/deployment.md`: hướng dẫn chạy.
- `docs/training-guide.md`: quy trình huấn luyện/đánh giá mô hình định hướng.

**Lưu ý:** Các module nhận dạng thật vẫn cần tải mô hình và môi trường tương ứng. Trích xuất giấy tờ dùng regex trên kết quả OCR nên cần người dùng đối chiếu; không xem là xác minh pháp lý.
