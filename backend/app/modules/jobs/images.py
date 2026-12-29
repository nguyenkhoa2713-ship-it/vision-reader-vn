"""Đọc ảnh dùng chung cho các model."""
from pathlib import Path

from PIL import Image, ImageOps

MAX_SIDE = 3000  # thu nhỏ ảnh quá lớn để không hết RAM


def prepare(image: Image.Image) -> Image.Image:
    """Tự xoay theo EXIF, nền trong suốt thành trắng, đổi sang ảnh xám."""
    image = ImageOps.exif_transpose(image)
    rgba = image.convert("RGBA")
    white = Image.new("RGBA", rgba.size, "white")
    gray = Image.alpha_composite(white, rgba).convert("L")
    gray.thumbnail((MAX_SIDE, MAX_SIDE))
    return gray


def upright_size(image: Image.Image) -> tuple[int, int]:
    """Kích thước ảnh như người dùng nhìn thấy, sau khi xoay theo EXIF."""
    width, height = image.size
    if image.getexif().get(0x0112) in (5, 6, 7, 8):  # các hướng xoay 90 độ
        return height, width
    return width, height


def load_gray(path: Path) -> Image.Image:
    with Image.open(path) as image:
        return prepare(image)
