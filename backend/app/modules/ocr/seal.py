"""Tìm con dấu đỏ, xanh theo màu và hình dạng (tròn, vuông, hoặc chữ nhật có khung), không cần mô hình."""
import base64
from io import BytesIO
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

MAX_PAGES = 5
MAX_SEALS = 10


def color_pages(path: Path):
    """Từng trang ở dạng ảnh màu, cạnh dài tối đa 2000."""
    if path.suffix != ".pdf":
        with Image.open(path) as image:
            rgba = ImageOps.exif_transpose(image).convert("RGBA")
        flat = Image.alpha_composite(Image.new("RGBA", rgba.size, "white"), rgba).convert("RGB")
        flat.thumbnail((2000, 2000))
        yield flat
        return
    import pypdfium2

    document = pypdfium2.PdfDocument(path)
    try:
        for page in document:
            yield page.render(scale=min(200 / 72, 2000 / max(page.get_size()))).to_pil().convert("RGB")
    finally:
        document.close()


# khoảng màu HSV; đỏ nằm ở hai đầu vòng màu
COLORS = {
    "đỏ": [((0, 70, 60), (10, 255, 255)), ((160, 70, 60), (180, 255, 255))],
    "xanh": [((100, 70, 50), (140, 255, 255))],
}


def has_frame(mask: np.ndarray, rect, thickness: int) -> bool:
    """Cả 4 cạnh của khung chữ nhật (có thể xoay) đều có nét chạy dọc theo."""
    center, (w, h), angle = rect
    corners = cv2.boxPoints((center, (w - thickness, h - thickness), angle))  # lùi vào giữa nét viền
    near = cv2.dilate(mask, np.ones((thickness, thickness), np.uint8))  # cho phép nét lệch vài điểm ảnh
    for start, end in zip(corners, np.roll(corners, -1, axis=0)):
        side = np.zeros_like(mask)
        cv2.line(side, [int(v) for v in start], [int(v) for v in end], 255, 1)
        if np.count_nonzero(side & near) < 0.8 * max(np.count_nonzero(side), 1):
            return False
    return True


def find_seals(image: Image.Image) -> list[tuple[int, int, int, int, str]]:
    """(x, y, rộng, cao, màu) của các vùng giống con dấu."""
    hsv = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2HSV)
    side = max(image.size)
    gap = max(side // 150, 5)  # nối các nét đứt của cùng một dấu
    seals = []
    for name, ranges in COLORS.items():
        mask = np.bitwise_or.reduce([cv2.inRange(hsv, low, high) for low, high in ranges])
        joined = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (gap, gap)))
        contours, _ = cv2.findContours(joined, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            hull = cv2.contourArea(cv2.convexHull(contour))
            # tròn hoặc vuông: đủ lớn, bao lồi lấp phần lớn khung (tròn ~0.78, vuông ~1)
            compact = min(w, h) >= side * 0.06 and 0.6 <= w / h <= 1.7 and hull >= 0.6 * w * h
            # chữ nhật dẹt: phải có khung viền, để không nhận nhầm dòng chữ màu
            rect = cv2.minAreaRect(contour)
            short, long = sorted(rect[1])
            framed = (short >= side * 0.035 and long >= side * 0.12 and long <= short * 5
                      and hull >= 0.85 * short * long and has_frame(joined, rect, gap))
            if compact or framed:
                seals.append((x, y, w, h, name))
    return sorted(seals, key=lambda s: (s[1], s[0]))


def crop_url(image: Image.Image, box: tuple) -> str:
    x, y, w, h = box[:4]
    crop = image.crop((max(x - 8, 0), max(y - 8, 0), min(x + w + 8, image.width), min(y + h + 8, image.height)))
    crop.thumbnail((300, 300))
    buffer = BytesIO()
    crop.save(buffer, "PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()
