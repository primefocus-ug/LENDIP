"""
aba_uganda/celery.py
====================
Celery application configuration for ABA Uganda.

Start the worker on your VPS (run in separate terminal / supervisor process):
    celery -A aba_uganda worker --loglevel=info

Start the beat scheduler (sends periodic tasks):
    celery -A aba_uganda beat --loglevel=info --scheduler django_celery_beat.schedulers:DatabaseScheduler

On Windows (local dev) — use eventlet:
    pip install eventlet
    celery -A aba_uganda worker --loglevel=info --pool=eventlet
"""

import os
from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "aba_uganda.settings")

app = Celery("aba_uganda")

# Read config from Django settings, namespace="CELERY"
app.config_from_object("django.conf:settings", namespace="CELERY")

# Auto-discover tasks.py in every installed app
app.autodiscover_tasks()


@app.task(bind=True, ignore_result=True)
def debug_task(self):
    print(f"Request: {self.request!r}")
