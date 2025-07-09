# from __future__ import absolute_import, unicode_literals
# import os
# from celery import Celery
# from django.conf import settings

# os.environ.setdefault("DJANGO_SETTINGS_MODULE", "smart_maintenance.settings")

# app = Celery("smart_maintenance")

# app.config_from_object("django.conf:settings", namespace="CELERY")

# app.autodiscover_tasks(lambda: settings.INSTALLED_APPS)

# smart_maintenance/celery.py
from __future__ import absolute_import, unicode_literals
import os
from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "smart_maintenance.settings")

app = Celery("smart_maintenance")

# Explicitly tell Celery to discover tasks from both apps
app.config_from_object("django.conf:settings", namespace="CELERY")

# Auto-discover tasks in both apps (smart_maintenance and maintenance)
app.autodiscover_tasks(['smart_maintenance', 'maintenance'])

@app.task(bind=True)
def debug_task(self):
    print('Task Registered: {}'.format(self.request))