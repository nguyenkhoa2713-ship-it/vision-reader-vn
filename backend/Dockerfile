FROM python:3.12-slim
WORKDIR /code
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-vie libglib2.0-0 libgl1 libgomp1 fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Chữ viết tay: PyTorch bản CPU, VietOCR và model tải sẵn
RUN pip install --no-cache-dir torch==2.16.0 torchvision==0.29.2 --index-url https://download.pytorch.org/whl/cpu
RUN pip install --no-cache-dir einops==0.2.0 gdown==4.4.0 pyyaml requests tqdm \
    && pip install --no-cache-dir --no-deps vietocr==0.3.13
COPY tai_vietocr.py /tmp/
RUN python /tmp/tai_vietocr.py
# Tìm chữ ký: thư viện và mô hình tải sẵn
RUN pip install --no-cache-dir transformers==4.57.6 timm==1.0.28
COPY tai_chuky.py /tmp/
RUN python /tmp/tai_chuky.py
COPY . .
