"""Đọc bảng có kẻ khung: nắn thẳng từng bảng, tìm đường kẻ bằng OpenCV rồi đọc từng ô bằng Tesseract."""
import re

import cv2
import numpy as np
import pytesseract
from PIL import Image

from app.core.config import settings

MAX_CELLS = 300  # tổng số ô một lần đọc; mỗi ô gọi Tesseract một lần nên nhiều hơn thì quá chậm
MARGIN = 6  # viền trắng quanh bảng đã nắn
# số có dấu phân nhóm nghìn, có thể lẫn chữ S, O do đọc nhầm
GROUPED = re.compile(r"(?<![\w-])[\dSOo]{1,3}(?:[.,][\dSOo]{3})+(?![\w-])")


def fix_digits(text: str) -> str:
    """"S.000" thành "5.000". Chỉ sửa khi cụm đó đã có ít nhất một chữ số thật."""
    def fix(match: re.Match) -> str:
        value = match.group()
        return value.translate(str.maketrans("SOo", "500")) if re.search(r"\d", value) else value
    return GROUPED.sub(fix, text)


def binarize(gray: np.ndarray) -> np.ndarray:
    return cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 31, 15)


def remove_lines(image: Image.Image) -> Image.Image:
    """Xóa các đường kẻ dài để Tesseract đọc được chữ trong bảng khi xét chiều của trang."""
    gray = np.array(image)
    ink = binarize(gray)
    lines = (cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((1, 80), np.uint8))
             | cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((80, 1), np.uint8)))
    gray[cv2.dilate(lines, np.ones((3, 3), np.uint8)) > 0] = 255
    return Image.fromarray(gray)


def line_positions(mask: np.ndarray, axis: int) -> list[int]:
    """Vị trí giữa của từng đường kẻ, theo hàng (axis=1) hoặc cột (axis=0)."""
    size = mask.shape[axis]
    hits = np.flatnonzero((mask > 0).sum(axis=axis) > size * 0.5)
    groups = np.split(hits, np.flatnonzero(np.diff(hits) > 3) + 1)
    return [int(g.mean()) for g in groups if len(g)]


def flatten(gray: np.ndarray, contour: np.ndarray) -> np.ndarray:
    """Kéo 4 góc của khung bảng về hình chữ nhật (sửa ảnh chụp nghiêng, méo phối cảnh)."""
    hull = cv2.convexHull(contour)
    quad = cv2.approxPolyDP(hull, 0.02 * cv2.arcLength(hull, True), True)
    points = (quad if len(quad) == 4 else cv2.boxPoints(cv2.minAreaRect(hull))).reshape(4, 2).astype(np.float32)
    total, diff = points.sum(axis=1), points[:, 1] - points[:, 0]
    # thứ tự: trên trái, trên phải, dưới phải, dưới trái
    corners = np.float32([points[total.argmin()], points[diff.argmin()], points[total.argmax()], points[diff.argmax()]])
    width = int(max(np.linalg.norm(corners[1] - corners[0]), np.linalg.norm(corners[2] - corners[3])))
    height = int(max(np.linalg.norm(corners[3] - corners[0]), np.linalg.norm(corners[2] - corners[1])))
    m = MARGIN
    target = np.float32([[m, m], [m + width, m], [m + width, m + height], [m, m + height]])
    matrix = cv2.getPerspectiveTransform(corners, target)
    return cv2.warpPerspective(gray, matrix, (width + 2 * m, height + 2 * m), borderValue=255)


def find_grids(image: Image.Image) -> list[tuple[np.ndarray, list[int], list[int], tuple]]:
    """Các bảng trên trang, từ trên xuống: (ảnh bảng đã nắn, vị trí hàng kẻ, vị trí cột kẻ, khung trên trang)."""
    gray = np.array(image)
    contours, _ = cv2.findContours(binarize(gray), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    grids = []
    for contour in sorted(contours, key=lambda c: cv2.boundingRect(c)[1]):
        x, y, w, h = cv2.boundingRect(contour)
        if w < gray.shape[1] * 0.2 or h < 40:  # quá nhỏ để là bảng
            continue
        table = flatten(gray, contour)
        ink = binarize(table)
        height, width = ink.shape
        flat = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((1, max(width // 20, 20)), np.uint8))
        tall = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((max(height // 20, 20), 1), np.uint8))
        ys, xs = line_positions(flat, 1), line_positions(tall, 0)
        if len(ys) >= 2 and len(xs) >= 2 and (len(ys) - 1) * (len(xs) - 1) >= 2:
            grids.append((table, ys, xs, (x, y, w, h)))
    return grids


def read_cell(cell: np.ndarray) -> str:
    if min(cell.shape) < 8 or cell.std() < 10:
        return ""  # ô trống
    cell = cv2.resize(cell, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    text = pytesseract.image_to_string(Image.fromarray(cell), lang=settings.ocr_lang, config="--psm 6", timeout=10)
    return fix_digits(" ".join(text.split()))


def read_grid(table: np.ndarray, ys: list[int], xs: list[int], box: tuple | None = None) -> list[list[str]]:
    return [[read_cell(table[top + 4:bottom - 4, left + 4:right - 4]) for left, right in zip(xs, xs[1:])]
            for top, bottom in zip(ys, ys[1:])]
