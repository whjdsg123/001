import os
from celery import Celery
from django.conf import settings

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'admin_system.settings')

app = Celery('admin_system')

app.config_from_object('django.conf:settings', namespace='CELERY')

app.autodiscover_tasks()

app.conf.beat_schedule = {
    'check-overdue-items-every-10-minutes': {
        'task': 'notification_system.tasks.check_overdue_items_task',
        'schedule': 600.0,
    },
    'check-meeting-reminders-every-hour': {
        'task': 'notification_system.tasks.check_meeting_reminders_task',
        'schedule': 3600.0,
    },
    'check-supply-reminders-every-6-hours': {
        'task': 'notification_system.tasks.check_supply_reminders_task',
        'schedule': 21600.0,
    },
}

app.conf.timezone = 'Asia/Shanghai'


@app.task(bind=True)
def debug_task(self):
    print(f'Request: {self.request!r}')
