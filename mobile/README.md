# App Android (Expo SDK 58)

Đăng nhập, ghi xe vào / ra (cần tài khoản admin), quét chữ từ ảnh hoặc PDF. Lịch sử quét chữ có tìm, lọc và xóa kết quả.

Trên kết quả quét: đọc bảng, tìm con dấu, chữ ký, hỏi đáp, tóm tắt, dịch. Trong Cài đặt: bảng giá, sức chứa, vé tháng, chặn biển, API Key, webhook.

1. Backend: `cd backend && docker compose up -d`
2. Mở tunnel (cửa sổ riêng): `cloudflared tunnel --url http://localhost:8000`
3. `cd mobile && npm install && npx expo start`, rồi quét mã bằng Expo Go.
4. Trong app, nhập địa chỉ `https://....trycloudflare.com` vừa in ra.
