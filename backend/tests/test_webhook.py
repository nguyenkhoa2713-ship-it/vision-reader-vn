import hashlib
import hmac
import json
import socket

import pytest

from app.core.models import File, Job, User
from app.modules.jobs import webhook
from tests.helpers import sign_in


def fake_dns(address):
    return lambda *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, 443))]


@pytest.mark.parametrize("address", ["127.0.0.1", "10.0.0.5", "192.168.1.1", "169.254.169.254", "172.17.0.1"])
def test_internal_addresses_are_refused(monkeypatch, address):
    monkeypatch.setattr(webhook.socket, "getaddrinfo", fake_dns(address))
    with pytest.raises(ValueError):
        webhook.public_address("https://vi-du.com/hook")


def test_register_and_deliver(auth_client, monkeypatch):
    monkeypatch.setattr(webhook.socket, "getaddrinfo", fake_dns("93.184.215.14"))
    owner = sign_in(auth_client)
    assert auth_client.put("/webhook", json={"url": "http://vi-du.com"}, headers=owner).status_code == 400
    secret = auth_client.put("/webhook", json={"url": "https://vi-du.com/h"}, headers=owner).json()["secret"]
    assert auth_client.get("/webhook", headers=owner).json() == {"url": "https://vi-du.com/h"}
    with auth_client.make_session() as db:
        user = db.query(User).one()
        file = File(user_id=user.id, path="x.png", original_name="x.png", type="image/png", size=1)
        db.add(file)
        db.flush()
        job = Job(user_id=user.id, file_id=file.id, type="ocr", status="done")
        db.add(job)
        db.commit()
    sent = []
    monkeypatch.setattr(webhook, "post", lambda *args: sent.append(args))
    webhook.deliver(job.id, auth_client.make_session)
    [(url, used, body)] = sent
    assert url == "https://vi-du.com/h" and json.loads(body) == {"event": "job.done", "job_id": job.id}
    assert webhook.sign(used, body) == "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    assert auth_client.delete("/webhook", headers=owner).status_code == 204
    webhook.deliver(job.id, auth_client.make_session)
    assert len(sent) == 1
