# Cải tiến đọc chữ in và chữ viết tay

## Mục đích
Có cải tiến đo được cho cả hai tính năng: chữ in trước, viết tay sau.

## Hiện trạng (commit 398f0b5)
- Chữ in: Tesseract. Xử lý trước gồm xoay theo EXIF, đổi sang xám, thu nhỏ ảnh quá lớn. Độ tin cậy thấp thì thử xoay 90/180/270 độ. Chưa có bước làm đều sáng, chỉnh nghiêng nhẹ hay phóng to chữ nhỏ.
- Viết tay (thử nghiệm): RapidOCR tìm ô chữ, VietOCR đọc từng dòng, chọn giữa ảnh xuôi và ảnh lộn ngược.
- Mốc: chữ in 91%, viết tay 29% đúng ký tự. Chỉ 5 ảnh mỗi loại, đã cắt sát chữ, viết tay của một người.

## Mục tiêu (đề xuất, chưa bảo đảm đạt)
- Chữ in: khoảng 95% đúng ký tự trên bộ cất riêng.
- Viết tay: 70% đúng ký tự trên bộ cất riêng.
- Báo thêm số ảnh đúng hoàn toàn và số ảnh sai mà tin cậy từ 90%.

## Không làm
- Không đổi phần đọc biển số, chữ số, bảng, con dấu.
- Không gửi ảnh người dùng sang dịch vụ ngoài.
- Không đưa ảnh, dữ liệu cá nhân hay trọng số model lên repo.

## Giai đoạn 0: bộ đo
- Khoảng 30 ảnh chữ in; khoảng 100 dòng viết tay từ ít nhất 5 người, cả giấy trơn và giấy ô li.
- Hai thư mục: `bo_anh/thu` để thử sửa, `bo_anh/cat` chỉ chấm khi kết thúc một giai đoạn.
- Viết tay chia theo người: người có mặt ở `cat` không có mặt ở `thu`.
- `cham_diem.py` nhận tên thư mục cần chấm.
- Đo lại mốc trên cả hai bộ trước khi sửa gì.

## Giai đoạn 1: chữ in
Thử từng bước một: làm đều sáng, chỉnh nghiêng nhẹ, phóng to chữ nhỏ. Giữ bước nào tăng điểm trên `thu` và không làm ảnh vốn đọc tốt bị tệ đi. Chạy lại test đọc bảng vì dùng chung đường xử lý.

## Giai đoạn 2: viết tay
1. Bỏ bước tự đọc ảnh lộn ngược. Đánh đổi: ảnh chụp ngược sẽ không đọc được.
2. Thử xoá đường kẻ ô.
3. Nếu dòng cắt sạch mà vẫn đọc sai: fine-tune VietOCR trên Colab. Kiểm tra điều kiện sử dụng của bộ dữ liệu công khai trước.

Nếu sau 4 tuần fine-tune chưa đạt 70%, giữ nhãn "thử nghiệm" và báo con số thật.

## Các cách đã cân nhắc
| Cách | Đánh đổi | Chọn |
|---|---|---|
| Xử lý ảnh trước, fine-tune sau | Rẻ, biết được nguyên nhân; có thể không đủ cho viết tay | Có |
| Fine-tune ngay | Có thể tăng nhiều; tốn dữ liệu, chưa biết model có phải nút thắt | Không |
| Dịch vụ OCR ngoài | Nhanh; tốn phí, ảnh rời máy | Không |

## Làm việc nhóm
Mỗi bước một nhánh và PR. Báo `khoa nguyen` trước khi sửa phần chữ in. Chia việc gom ảnh và gõ đáp án cho cả nhóm.
