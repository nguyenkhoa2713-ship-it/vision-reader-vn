"""Tìm con dấu đỏ theo màu và hình dạng (gần tròn hoặc vuông), không cần mô hình."""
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


def find_seals(image: Image.Image) -> list[tuple[int, int, int, int]]:
    """Khung (x, y, rộng, cao) của các vùng đỏ giống con dấu."""
    hsv = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2HSV)
    # đỏ nằm ở hai đầu vòng màu
    red = cv2.inRange(hsv, (0, 70, 60), (10, 255, 255)) | cv2.inRange(hsv, (160, 70, 60), (180, 255, 255))
    side = max(image.size)
    gap = max(side // 150, 5)  # nối các nét đứt của cùng một dấu
    joined = cv2.morphologyEx(red, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (gap, gap)))
    contours, _ = cv2.findContours(joined, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    seals = []
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        hull = cv2.contourArea(cv2.convexHull(contour))
        # đủ lớn, không dẹt như dòng chữ, và bao lồi lấp phần lớn khung (tròn ~0.78, vuông ~1)
        if min(w, h) >= side * 0.06 and 0.6 <= w / h <= 1.7 and hull >= 0.6 * w * h:
            seals.append((x, y, w, h))
    return sorted(seals, key=lambda s: (s[1], s[0]))


def crop_url(image: Image.Image, box: tuple[int, int, int, int]) -> str:
    x, y, w, h = box
    crop = image.crop((max(x - 8, 0), max(y - 8, 0), min(x + w + 8, image.width), min(y + h + 8, image.height)))
    crop.thumbnail((300, 300))
    buffer = BytesIO()
    crop.save(buffer, "PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()
