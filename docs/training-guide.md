# Quy trình phát triển và đánh giá mô hình

Quy trình định hướng:

1. Người dùng sửa kết quả OCR và gửi correction.
2. Admin duyệt correction; chỉ correction `approved` mới được dùng làm nhãn chuẩn.
3. Xuất ảnh/crop cùng nhãn thành dataset có phiên bản.
4. Chia train/validation/test theo tài liệu hoặc nguồn ảnh để tránh rò rỉ dữ liệu.
5. Huấn luyện model và đánh giá Accuracy/Exact Match, CER, WER, confusion matrix, p50/p95 latency.
6. Chạy smoke test, lưu checksum/metadata, rồi mới kích hoạt model mới; giữ khả năng rollback.

Trong gói hiện tại, bước trích xuất dữ liệu, benchmark, model registry và rollback vẫn là hạng mục cần triển khai; không tự động huấn luyện lại model.
