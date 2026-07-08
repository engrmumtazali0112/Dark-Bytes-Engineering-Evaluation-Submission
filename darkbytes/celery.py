import os
from celery import Celery
from celery.schedules import crontab

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'darkbytes.settings')

app = Celery('darkbytes')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()

# Periodic tasks for cleanup
app.conf.beat_schedule = {
    'cleanup-old-notifications': {
        'task': 'chat.tasks.cleanup_old_notifications',
        'schedule': crontab(hour=2, minute=0),
    },
}


@app.task(bind=True)
def debug_task(self):
    print(f'Request: {self.request!r}')
