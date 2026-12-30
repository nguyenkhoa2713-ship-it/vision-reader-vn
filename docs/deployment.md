# Chạy dự án

## Backend

1. Cài Docker Desktop và Docker Compose.
2. Vào thư mục `backend/`, sao chép `.env.example` thành `.env`.
3. Tạo `JWT_SECRET` dài ít nhất 32 ký tự.
4. Chạy `docker compose up --build`.
5. Mở `http://localhost:8000/health` và `http://localhost:8000/docs`.

Migration `0007` được áp dụng khi service migrate khởi động. Không chạy thử nghiệm PostgreSQL lên database đang chứa dữ liệu: test PostgreSQL trong repo sẽ xóa schema `public` của database có hậu tố `_test`.

## Web

```bash
cd web
cp .env.example .env
npm ci
npm run build
npm run dev
```

Đặt `VITE_API_URL` trỏ tới địa chỉ FastAPI nếu API không chạy tại `http://localhost:8000`.

## PDF export

Dockerfile cài `fonts-dejavu-core` để PDF hỗ trợ tiếng Việt. Khi chạy ngoài Docker, máy chủ cần có font Unicode DejaVu Sans hoặc Arial.
