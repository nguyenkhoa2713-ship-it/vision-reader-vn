"""Kiểm tra một người viết không nằm ở cả bộ thử (bo_anh/thu) lẫn bộ cất riêng (bo_anh/cat).

Tên ảnh viết tay: <nguoi>_<tron|oli>_<so>.jpg, ví dụ an_oli_01.jpg.
"""
import csv
import re
from pathlib import Path

NAME = re.compile(r"(.+)_(tron|oli)_\d+\.\w+")


def writers(folder: Path) -> tuple[set[str], list[str]]:
    """Trả (tên người viết chữ thường, tên file sai quy ước) của các dòng loại hand."""
    found, wrong = set(), []
    with open(folder / "nhan.csv", encoding="utf-8-sig", newline="") as file:
        delimiter = ";" if ";" in file.readline() else ","
        file.seek(0)
        for row in csv.DictReader(file, delimiter=delimiter):
            if row["loai"].strip() != "hand":
                continue
            name = row["ten_anh"].strip()
            match = NAME.fullmatch(name.lower())
            if match:
                found.add(match[1])
            else:
                wrong.append(name)
    return found, wrong


def main(root: Path = Path("bo_anh")):
    sets, problems = [], []
    for part in ("thu", "cat"):
        if not (root / part / "nhan.csv").is_file():
            print(f"Không thấy {root / part / 'nhan.csv'}")
            return
        found, wrong = writers(root / part)
        sets.append(found)
        problems += [f"Sai tên: {part}/{name}" for name in wrong]
    problems += [f"Người viết có ở cả hai bộ: {name}" for name in sorted(sets[0] & sets[1])]
    print("\n".join(problems) or "Ổn")


if __name__ == "__main__":
    main()
