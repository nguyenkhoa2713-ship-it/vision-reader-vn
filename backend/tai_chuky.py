"""Tải mô hình tìm chữ ký lúc build Docker, lưu vào /opt/signature để chạy không cần mạng."""
import sys

from PIL import Image
from transformers import AutoConfig, AutoImageProcessor, AutoModelForObjectDetection

NAME = "tech4humans/conditional-detr-50-signature-detector"
TARGET = sys.argv[1] if len(sys.argv) > 1 else "/opt/signature"

config = AutoConfig.from_pretrained(NAME)
config.use_pretrained_backbone = False  # trọng số đã nằm trong mô hình, không tải thêm khi chạy
AutoModelForObjectDetection.from_pretrained(NAME, config=config).save_pretrained(TARGET)
processor = AutoImageProcessor.from_pretrained(NAME)
processor.save_pretrained(TARGET)
# chạy thử một ảnh trắng: thiếu thư viện thì build báo lỗi ngay
model = AutoModelForObjectDetection.from_pretrained(TARGET, local_files_only=True)
model(**processor(images=Image.new("RGB", (640, 640), "white"), return_tensors="pt"))
