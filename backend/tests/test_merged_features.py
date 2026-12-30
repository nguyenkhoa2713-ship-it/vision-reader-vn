from app.core.models import File, Job, Result, User
from app.modules.jobs import export
from app.modules.ocr.extractor import extract_document
from tests.helpers import sign_in


def test_plate_validate_requires_login_and_normalizes(auth_client):
    headers = sign_in(auth_client)
    assert auth_client.post("/plate/validate", json={"plate": "30A12345"}).status_code == 401
    response = auth_client.post("/plate/validate", json={"plate": "30a-123.45"}, headers=headers)
    assert response.status_code == 200
    assert response.json()["normalized"] == "30A12345"
    assert response.json()["valid_format"] is True


def test_extractors_return_fields_and_mark_incomplete():
    invoice = extract_document("SO HOA DON: AA/24E 000123\nNGAY LAP: 12/12/2026\nMA SO THUE: 0123456789\nTONG CONG: 1.200.000 VND", "invoice")
    assert invoice["fields"]["invoice_number"] == "AA/24E"
    assert invoice["fields"]["tax_code"] == "0123456789"
    assert invoice["needs_manual_review"] is True

    cccd = extract_document("So can cuoc: 012345678901\nHo va ten: NGUYEN VAN A\nNgay sinh: 01/02/2000", "cccd")
    assert cccd["fields"]["id_number"] == "012345678901"
    assert cccd["fields"]["full_name"] == "NGUYEN VAN A"


def test_extract_endpoint_saves_structured_json(auth_client):
    headers = sign_in(auth_client)
    with auth_client.make_session() as db:
        user = db.query(User).filter_by(email="a@example.com").one()
        file = File(user_id=user.id, path="file.png", original_name="file.png", type="image/png", size=100)
        db.add(file)
        db.flush()
        job = Job(user_id=user.id, file_id=file.id, type="ocr", status="done")
        db.add(job)
        db.flush()
        result = Result(job_id=job.id, page=1, content="SO HOA DON: HD001\nMA SO THUE: 0123456789\nTONG CONG: 500000 VND")
        db.add(result)
        db.commit()
        job_id, result_id = job.id, result.id
    response = auth_client.post("/ocr/extract", json={"job_id": job_id, "doc_type": "invoice"}, headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()["fields"]["invoice_number"] == "HD001"
    with auth_client.make_session() as db:
        assert db.get(Result, result_id).structured_json["doc_type"] == "invoice"


def test_export_csv_and_xlsx():
    rows = [{"page": 1, "result_id": 4, "content": "Văn bản", "corrected_content": "Đã sửa",
             "confidence": 0.98, "bbox": [1, 2, 3, 4], "time_seconds": None, "review_status": "approved"}]
    csv_data = export.to_csv(rows)
    assert csv_data.startswith(b"\xef\xbb\xbf")
    assert "Văn bản".encode("utf-8") in csv_data
    xlsx_data = export.to_xlsx(rows, 9)
    assert xlsx_data.startswith(b"PK")


def test_new_routes_check_permissions(auth_client):
    body = {"job_id": 1, "doc_type": "invoice"}
    assert auth_client.post("/ocr/extract", json=body).status_code == 401
    assert auth_client.post("/plate/recognize").status_code == 401
    assert auth_client.get("/parking/dashboard").status_code == 401
    headers = sign_in(auth_client)
    assert auth_client.get("/parking/dashboard", headers=headers).status_code == 403
    with auth_client.make_session() as db:
        owner = User(email="chu@example.com", password_hash="x")
        db.add(owner)
        db.flush()
        file = File(user_id=owner.id, path="f.png", original_name="f.png", type="image/png", size=1)
        db.add(file)
        db.flush()
        job = Job(user_id=owner.id, file_id=file.id, type="ocr", status="done")
        db.add(job)
        db.commit()
        body["job_id"] = job.id
    assert auth_client.post("/ocr/extract", json=body, headers=headers).status_code == 404


def test_extractor_keeps_accents_and_reads_real_layouts():
    cccd = extract_document("Họ và tên: NGUYỄN VĂN ĐỨC", "cccd")
    assert cccd["fields"]["full_name"] == "NGUYỄN VĂN ĐỨC"
    text = "Tổng cộng tiền thanh toán:\nThuế GTGT 10%\nTổng cộng: 1.200.000 đồng"
    invoice = extract_document(text, "invoice")["fields"]
    assert invoice["total_amount"] == "1.200.000 đồng"
    assert invoice["vat"] is None
    car = extract_document("Biển số đăng ký: 59-X1 123.45", "vehicle_registration")
    assert car["fields"]["plate"] == "59-X1 123.45"


def test_export_never_creates_formulas():
    from io import BytesIO

    from openpyxl import load_workbook

    rows = [{"content": "=1+1"}]
    cell = load_workbook(BytesIO(export.to_xlsx(rows, 1))).active["C2"]
    assert (cell.data_type, cell.value) == ("s", "=1+1")
    assert b"'=1+1" in export.to_csv(rows)
