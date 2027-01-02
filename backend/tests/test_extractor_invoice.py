from app.modules.ocr.extractor import extract_document, guess_type


def test_hoa_don_ghi_ngay_va_tong_tien():
    text = "Ngày 31/12/2026\nMã số thuế: 0312345678\nTổng tiền: 1.250.000 đ"
    fields = extract_document(text, "invoice")["fields"]
    assert fields["issue_date"] == "31/12/2026"
    assert fields["total_amount"] == "1.250.000"


def test_hoa_don_ban_le():
    text = "DONG TAY\nBARBERSHOP\nNgay: 30/12/2026\nTONG CONG:\nOd"
    fields = extract_document(text, "invoice")["fields"]
    assert fields["seller"] == "DONG TAY BARBERSHOP"
    assert fields["total_amount"] == "0"


def test_nam_thieu_so_thi_bo_qua():
    assert extract_document("Ngay: 30/12/202", "invoice")["fields"]["issue_date"] is None


def test_tu_nhan_loai_giay_to():
    assert guess_type("HÓA ĐƠN BÁN HÀNG\nTổng tiền: 5.000") == "invoice"
    assert guess_type("PHIEU THU\nNguoi nop: A") == "receipt"
    assert guess_type("GIẤY CHỨNG NHẬN ĐĂNG KÝ XE\nSố máy: 1\nSố khung: 2") == "vehicle_registration"
    assert guess_type("CĂN CƯỚC CÔNG DÂN\nSố: 012345678901") == "cccd"
    assert guess_type("Biên bản họp về vật tư, tổng cộng ba người") is None


def test_don_vi_ban_co_hoac_khong_co_chu_hang():
    for label in ("Đơn vị bán", "Đơn vị bán hàng"):
        fields = extract_document(f"{label}: Cửa hàng Thử Nghiệm", "invoice")["fields"]
        assert fields["seller"] == "Cửa hàng Thử Nghiệm"
