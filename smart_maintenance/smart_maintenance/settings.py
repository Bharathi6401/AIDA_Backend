import os
from pathlib import Path
import logging
import time
import pytz
from datetime import datetime
import os

from celery.schedules import crontab


BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.getenv("SECRET_KEY", "SKYRICH-USER-PLATFORM")



MAX_IMAGE_SIZE=int(os.getenv("MAX_IMAGE_SIZE"))
MAX_MANUAL_SIZE=int(os.getenv("MAX_MANUAL_SIZE"))
MAX_VIDEO_SIZE=int(os.getenv("MAX_VIDEO_SIZE", "104857600"))

DEBUG = os.getenv("DEBUG", "True") == "True"

MEDIA_URL = "/skyrich_platform/"
MEDIA_ROOT = os.getenv("DJANGO_MEDIA_ROOT", "/home/uploads")

DATA_UPLOAD_MAX_MEMORY_SIZE = int(os.getenv("DATA_UPLOAD_MAX_MEMORY_SIZE", 104857600))
FILE_UPLOAD_MAX_MEMORY_SIZE = int(os.getenv("FILE_UPLOAD_MAX_MEMORY_SIZE", 104857600))
VIDEO_UPLOAD_MAX_MEMORY_SIZE = int(os.getenv("VIDEO_UPLOAD_MAX_MEMORY_SIZE", 104857600))

# SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
ALLOWED_HOSTS = ["*"]


EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = os.getenv("EMAIL_HOST", "smtp.gmail.com")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", 587))
EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", "True") == "True"
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", EMAIL_HOST_USER)


INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "smart_maintenance",
    "maintenance",
    "rest_framework",
    "rest_framework_simplejwt",
    "ninja",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "smart_maintenance.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "smart_maintenance.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("DB_NAME"),
        "USER": os.getenv("DB_USER"),
        "PASSWORD": os.getenv("DB_PASSWORD"),
        "HOST": os.getenv("DB_HOST", "localhost"),
        "PORT": os.getenv("DB_PORT"),
    }
}

# Password validation
# https://docs.djangoproject.com/en/5.2/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


# Internationalization
# https://docs.djangoproject.com/en/5.2/topics/i18n/

LANGUAGE_CODE = "en-us"

TIME_ZONE = "UTC"

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.2/howto/static-files/

STATIC_URL = "static/"

# Default primary key field type
# https://docs.djangoproject.com/en/5.2/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

CELERY_BROKER_URL = "redis://redis:6379/0"
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_TIMEZONE = "UTC"

CELERY_TASK_DEFAULT_QUEUE = "smart_maintenance"

CELERY_BEAT_SCHEDULE = {
    # Runs every 10 minutes; adjust as needed
    "trigger-ai-extraction": {
        "task": "smart_maintenance.trigger_extraction",
        "schedule": 120.0,
        "options": {
            "queue": "smart_maintenance",
        },
    },
}




# logging configurations

class ISTFormatter(logging.Formatter):
    """Custom formatter that converts timestamps to IST"""
    converter = lambda *args: datetime.now(pytz.timezone('Asia/Kolkata')).timetuple()
    
    def formatTime(self, record, datefmt=None):
        ct = self.converter(record.created)
        if datefmt:
            return time.strftime(datefmt, ct)
        return time.strftime("%Y-%m-%d %H:%M:%S", ct)



# PROJECT_NAME = 'smart_maintenance' 
# ROOT_LOG_DIR = f'/app_logs/{PROJECT_NAME}' 

# os.makedirs(ROOT_LOG_DIR, exist_ok=True) 
# LOG_FILENAME = os.path.join(ROOT_LOG_DIR, f"{PROJECT_NAME}.log")

# LOGGING = {
#     'version': 1,
#     'disable_existing_loggers': False,
#     'handlers': {
#         'daily_file': {
#             'level': 'DEBUG',
#             'class': 'logging.handlers.TimedRotatingFileHandler',
#             'filename': os.path.join(ROOT_LOG_DIR, f'{PROJECT_NAME}.log'),
#             'when': 'midnight',
#             'interval': 1,
#             'backupCount': 10000,  
#             'formatter': 'ist_verbose',
#             'encoding': 'utf-8',
#             'utc': False, 
#         },
#     },
#     'formatters': {
#         'ist_verbose': {
#             '()': ISTFormatter,
#             'format': '[{asctime}] {levelname} {name} - {message}',
#             'style': '{',
#             'datefmt': '%Y-%m-%d %H:%M:%S %Z', 
#         },
#     },
#     'root': {
#         'handlers': ['daily_file'],
#         'level': 'DEBUG',
#     },
# }


