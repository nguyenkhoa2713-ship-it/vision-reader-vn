import cham_diem


def make(folder, rows):
    folder.mkdir(exist_ok=True)
    (folder / "nhan.csv").write_text("ten_anh,loai,dap_an\n" + rows, encoding="utf-8")


def test_scores_given_folder_and_skips_missing_image(tmp_path, capsys):
    make(tmp_path, "a.jpg,hand,Chữ viết tay giả.\nthieu.jpg,hand,abc\n")
    (tmp_path / "a.jpg").write_bytes(b"x")
    cham_diem.main(tmp_path)
    out = capsys.readouterr().out
    assert "BỎ QUA  thieu.jpg" in out
    assert "đúng hoàn toàn 1/1" in out


def test_header_only_says_nothing_scored(tmp_path, capsys):
    make(tmp_path, "")
    cham_diem.main(tmp_path)
    assert "Không có ảnh nào được chấm" in capsys.readouterr().out


def test_missing_folder(tmp_path, capsys):
    cham_diem.main(tmp_path / "sai")
    assert "Không thấy" in capsys.readouterr().out
