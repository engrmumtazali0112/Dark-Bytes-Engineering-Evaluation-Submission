"""
Test settings: swaps Postgres -> SQLite and Redis cache -> local-memory cache
so `python manage.py test` (and CI) can run without any external services.
Use with: DJANGO_SETTINGS_MODULE=darkbytes.settings_test python manage.py test chat
"""
from .settings import *  # noqa

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'test_db.sqlite3',
    }
}

CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
    }
}

CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

MIDDLEWARE = [m for m in MIDDLEWARE if 'debug_toolbar' not in m]
INSTALLED_APPS = [a for a in INSTALLED_APPS if a != 'debug_toolbar']
