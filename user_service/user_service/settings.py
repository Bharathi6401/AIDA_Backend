import os
from pathlib import Path
from datetime import timedelta
import logging
import time
import pytz
from datetime import datetime


BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.getenv("SECRET_KEY", "SKYRICH-USER-PLATFORM")

DEBUG = os.getenv("DEBUG", "True") == "True"

# SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
ALLOWED_HOSTS = os.getenv("ALLOWED_HOSTS", "*").split(",")

MEDIA_URL = "/skyrich_platform/"
MEDIA_ROOT = os.getenv("DJANGO_MEDIA_ROOT", "/home/uploads")


INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework_simplejwt",
    "users",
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

AUTHENTICATION_BACKENDS = []

ROOT_URLCONF = "user_service.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "user_service.wsgi.application"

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

AUTH_USER_MODEL = "auth.User"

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

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": [],
}

PUBLIC_PATHS = [r"^/auth/", r"^/health/"]


JWT_REFRESH_TOKEN_DAYS = int(os.getenv("JWT_REFRESH_TOKEN_DAYS",1))
DISABLE_JWT_VALIDATION=int(os.getenv("DISABLE_JWT_VALIDATION",1))
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(hours=DISABLE_JWT_VALIDATION),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=JWT_REFRESH_TOKEN_DAYS),
    "ROTATE_REFRESH_TOKENS": True,
}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_L10N = True
USE_TZ = True

STATIC_URL = "/static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

HEALTH_CHECK = {
    "DISK_USAGE_MAX": 90,
    "MEMORY_MIN": 100,
}

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.BCryptSHA256PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]

CELERY_BROKER_URL = "redis://redis:6379/0"
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_TIMEZONE = "UTC"

DATA_UPLOAD_MAX_MEMORY_SIZE = int(os.getenv("DATA_UPLOAD_MAX_MEMORY_SIZE", 104857600))
FILE_UPLOAD_MAX_MEMORY_SIZE = int(os.getenv("FILE_UPLOAD_MAX_MEMORY_SIZE", 104857600))
VIDEO_UPLOAD_MAX_MEMORY_SIZE = int(os.getenv("VIDEO_UPLOAD_MAX_MEMORY_SIZE", 104857600))

CELERY_BEAT_SCHEDULE = {
    "delete-expired-refresh-tokens": {
        "task": "user_service.tasks.delete_expired_refresh_tokens",
        "schedule": 300.0,
    },
    "move_extracted_schedule_procedures": {
        "task": "user_service.tasks.move_extract_maintenance_procedures",
        "schedule": 100.0,
    },
}




# logging configurations

# class ISTFormatter(logging.Formatter):
#     """Custom formatter that converts timestamps to IST"""
#     converter = lambda *args: datetime.now(pytz.timezone('Asia/Kolkata')).timetuple()
    
#     def formatTime(self, record, datefmt=None):
#         ct = self.converter(record.created)
#         if datefmt:
#             return time.strftime(datefmt, ct)
#         return time.strftime("%Y-%m-%d %H:%M:%S", ct)
    
# PROJECT_NAME = 'user_service' 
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


