from io import BytesIO

from PIL import Image


def sign_in(client, email="a@example.com"):
    data = {"email": email, "password": "matkhau123"}
    client.post("/auth/register", json=data)
    token = client.post("/auth/login", json=data).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def upload_image(client, headers):
    buffer = BytesIO()
    Image.new("RGB", (20, 20), "white").save(buffer, "PNG")
    response = client.post("/files", files={"file": ("anh.png", buffer.getvalue())}, headers=headers)
    return response.json()["id"]
