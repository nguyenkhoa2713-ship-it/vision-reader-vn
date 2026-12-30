import os
import shutil

import yaml
from PIL import Image
from vietocr.tool.config import Cfg
from vietocr.tool.predictor import Predictor
from vietocr.tool.utils import download_weights

config = Cfg.load_config_from_name("vgg_transformer")
os.makedirs("/opt/vietocr", exist_ok=True)
shutil.copy(download_weights(config["weights"]), "/opt/vietocr/weights.pth")
config["weights"] = "/opt/vietocr/weights.pth"
config["device"] = "cpu"
config["cnn"]["pretrained"] = False
with open("/opt/vietocr/config.yml", "w", encoding="utf-8") as f:
    yaml.safe_dump(dict(config), f, allow_unicode=True)
# đọc thử một ảnh trắng: thiếu thư viện thì build báo lỗi ngay
Predictor(config).predict(Image.new("RGB", (120, 32), "white"))
