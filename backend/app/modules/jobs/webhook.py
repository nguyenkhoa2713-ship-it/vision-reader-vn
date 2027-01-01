"""Webhook: báo cho hệ thống ngoài khi công việc xong. Chỉ gửi mã công việc và trạng thái, không gửi nội dung."""
import hashlib
import hmac
import ipaddress
import json
import socket

import httpx

from app.core.models import Job, Webhook


def public_address(url: str) -> str:
    """Trả địa chỉ IP công khai của URL https. ValueError nếu không hợp lệ hoặc trỏ vào mạng nội bộ (chống SSRF)."""
    try:
        parsed = httpx.URL(url)
        if parsed.scheme != "https" or not parsed.host or parsed.userinfo:
            raise ValueError("URL phải bắt đầu bằng https:// và không kèm mật khẩu")
        found = socket.getaddrinfo(parsed.host, parsed.port or 443, type=socket.SOCK_STREAM)
    except (httpx.InvalidURL, OSError, UnicodeError):
        raise ValueError("Không phân giải được địa chỉ này")
    addresses = [item[4][0] for item in found]
    if not addresses or not all(ipaddress.ip_address(a.split("%")[0]).is_global for a in addresses):
        raise ValueError("Không được trỏ vào máy nội bộ hay mạng riêng")
    return addresses[0]


def sign(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def post(url: str, secret: str, body: bytes) -> None:
    """Gửi tới đúng IP vừa kiểm tra (tránh DNS đổi giữa chừng), không theo chuyển hướng. Lỗi thì ném httpx.HTTPError."""
    address = public_address(url)
    original = httpx.URL(url)
    headers = {"Host": original.netloc.decode(), "Content-Type": "application/json", "X-Signature": sign(secret, body)}
    with httpx.Client(timeout=5, trust_env=False) as client:
        with client.stream("POST", original.copy_with(host=address), content=body, headers=headers,
                           extensions={"sni_hostname": original.host}) as response:
            response.raise_for_status()  # 3xx, 4xx, 5xx đều coi là chưa nhận


def deliver(job_id: int, make_session) -> None:
    with make_session() as db:
        job = db.get(Job, job_id)
        if job is None or job.status not in ("done", "failed"):
            return
        hook = db.get(Webhook, job.user_id)
        if hook is None:
            return
        url, secret = hook.url, hook.secret
        body = json.dumps({"event": f"job.{job.status}", "job_id": job.id}).encode()
    post(url, secret, body)
