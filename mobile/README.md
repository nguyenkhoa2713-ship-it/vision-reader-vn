# App Android (Expo SDK 58)

Đăng nhập, chụp biển số, ghi xe vào / ra. Cần tài khoản admin.

1. Backend: `cd backend && docker compose up -d`
2. Mở tunnel (cửa sổ riêng): `cloudflared tunnel --url http://localhost:8000`
3. `cd mobile && npm install && npx expo start`, rồi quét mã bằng Expo Go.
4. Trong app, nhập địa chỉ `https://....trycloudflare.com` vừa in ra.
