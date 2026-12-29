"""Train model chữ số trên MNIST. Cần mạng ở lần chạy đầu để tải dữ liệu.

    docker compose run --rm worker python -m scripts.train_digit
"""
from pathlib import Path

import joblib
from sklearn.datasets import fetch_openml
from sklearn.neural_network import MLPClassifier

x, y = fetch_openml("mnist_784", version=1, return_X_y=True, as_frame=False)
x, y = x.astype("float32") / 255, y.astype(int)
model = MLPClassifier(hidden_layer_sizes=(256, 128), max_iter=50, early_stopping=True,
                      random_state=0, verbose=True)
model.fit(x[:60000], y[:60000])
print("Độ chính xác trên 10.000 ảnh test:", model.score(x[60000:], y[60000:]))
Path("models").mkdir(exist_ok=True)
joblib.dump(model, "models/digit.joblib", compress=3)
