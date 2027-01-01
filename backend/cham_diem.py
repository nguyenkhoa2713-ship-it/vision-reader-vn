"""Chấm độ đúng ký tự trên bộ ảnh bo_anh/ (nhãn ở bo_anh/nhan.csv: ten_anh,loai,dap_an)."""
import csv
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

from app.modules.jobs import engines

FOLDER = Path("bo_anh")
TYPES = {"ocr", "ocr_en", "hand", "digit", "plate"}


def clean(text: str, task: str) -> str:
    text = unicodedata.normalize("NFC", text)
    if task == "plate":
        return re.sub(r"[^A-Z0-9]", "", text.upper())
    return " ".join(text.split())


def distance(a: str, b: str) -> int:
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (x != y))
    return row[-1]


def accuracy(truth: str, read: str) -> float:
    return max(0.0, 1 - distance(truth, read) / len(truth))


def main(folder: Path = FOLDER):
    labels = folder / "nhan.csv"
    if not labels.is_file():
        print(f"Không thấy {labels}")
        return
    totals = defaultdict(list)
    with open(labels, encoding="utf-8-sig", newline="") as file:
        # Excel ở máy đặt tiếng Việt thường lưu CSV bằng dấu ";"
        delimiter = ";" if ";" in file.readline() else ","
        file.seek(0)
        for row in csv.DictReader(file, delimiter=delimiter):
            name, task = row["ten_anh"].strip(), row["loai"].strip()
            truth = clean(row["dap_an"], task)
            path = folder / name
            if task not in TYPES or not truth or not path.is_file():
                print(f"BỎ QUA  {name} (sai loại, thiếu đáp án hoặc thiếu ảnh)")
                continue
            try:
                _, found = engines.run(task, path)
            except Exception as error:  # một ảnh lỗi không làm dừng cả lượt chấm
                print(f"LỖI     {name}: {error}")
                found = []
            if task == "plate":  # ảnh có nhiều biển: lấy biển khớp nhất
                found = sorted(found, key=lambda d: -accuracy(truth, clean(d.content, task)))[:1]
            read = clean(" ".join(d.content for d in found), task)
            score = accuracy(truth, read)
            sure = [d.confidence for d in found if d.confidence is not None]
            shown = f"{sum(sure) / len(sure):.0%}" if sure else "-"
            # sai mà vẫn báo tin cậy cao: lỗi người dùng dễ bỏ qua nhất
            wrong_sure = read != truth and bool(sure) and sum(sure) / len(sure) >= 0.9
            totals[task].append((score, read == truth, wrong_sure))
            print(f"{score:>4.0%}  tin cậy {shown:>4}  {task:<6}  {name}")
            if score < 1:
                print(f"      đúng: {truth[:100]}\n      đọc : {read[:100]}")

    print("\n=== TỔNG KẾT ===")
    if not totals:
        print("Không có ảnh nào được chấm")
    for task, scores in sorted(totals.items()):
        mean = sum(score for score, _, _ in scores) / len(scores)
        exact = sum(ok for _, ok, _ in scores)
        risky = sum(bad for _, _, bad in scores)
        print(f"{task:<6} {len(scores):>3} ảnh  đúng ký tự {mean:.0%}  đúng hoàn toàn {exact}/{len(scores)}"
              f"  sai mà tin cậy từ 90% {risky}  {'ĐẠT' if mean >= 0.9 else 'CHƯA ĐẠT'}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else FOLDER)
