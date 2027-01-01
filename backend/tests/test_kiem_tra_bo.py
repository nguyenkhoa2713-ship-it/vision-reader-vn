from kiem_tra_bo import writers


def test_writers_and_bad_names(tmp_path):
    (tmp_path / "nhan.csv").write_text(
        "ten_anh,loai,dap_an\nAn_oli_01.jpg,hand,x\nan_tron_02.jpg,hand,y\n"
        "tay_01.jpg,hand,z\nin_01.jpg,ocr,t\n", encoding="utf-8")
    assert writers(tmp_path) == ({"an"}, ["tay_01.jpg"])
