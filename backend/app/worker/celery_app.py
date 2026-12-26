"""Celery configuration. Start with ``celery -A app.worker.celery_app worker``."""

from typing import Any

from celery import Celery
from celery.schedules import crontab
from celery.signals import setup_logging

from app.config import get_settings
from app.logging import configure_logging

celery_app = Celery("ctip", broker=get_settings().redis_url, include=["app.worker.tasks"])
celery_app.conf.update(
    task_ignore_result=True,  # Job outcomes are stored in import_jobs instead.
    # Acknowledge a task after it finishes, so a worker crash puts it back on the queue.
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_time_limit=1800,
    # Must exceed the time limit, or Redis hands a long task to a second worker.
    broker_transport_options={"visibility_timeout": 3600, "socket_connect_timeout": 2},
    broker_connection_retry_on_startup=True,
    task_publish_retry_policy={"max_retries": 1},
    timezone="UTC",
    beat_schedule={
        "refresh-saved-trials": {
            "task": "ctip.refresh_saved_trials",
            "schedule": crontab(hour="3", minute="0"),
        }
    },
)


@setup_logging.connect
def _use_json_logs(**_: Any) -> None:
    configure_logging(get_settings().log_level)
