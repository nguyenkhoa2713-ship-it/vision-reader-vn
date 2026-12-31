from app.modules.ocr.extractor import extract_document


def test_hoa_don_ghi_ngay_va_tong_tien():
    text = "Ngày 31/12/2026\nMã số thuế: 0312345678\nTổng tiền: 1.250.000 đ"
    fields = extract_document(text, "invoice")["fields"]
    assert fields["issue_date"] == "31/12/2026"
    assert fields["total_amount"] == "1.250.000"
