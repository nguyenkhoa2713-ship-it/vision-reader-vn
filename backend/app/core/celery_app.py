from celery import Celery

from app.core.config import settings

celery = Celery("worker", broker=settings.redis_url, backend=settings.redis_url,
                include=["app.modules.jobs.tasks"])
# Redis ngừng thì báo lỗi nhanh, không để yêu cầu treo
celery.conf.broker_transport_options = {"socket_connect_timeout": 3, "socket_timeout": 3}


@celery.task(name="ping")
def ping() -> str:
    return "pong"
