import os
from pathlib import Path
import logging
import logging.handlers
import time
import pytz
from datetime import datetime
import os


MEDIA_URL = "/media/"
MEDIA_ROOT = os.getenv("DJANGO_MEDIA_ROOT", "/home/uploads")

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.getenv("SECRET_KEY", "SKYRICH-USER-PLATFORM")

DEBUG = os.getenv("DEBUG", "True") == "True"

# SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
ALLOWED_HOSTS = ["*"]


INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "ninja",
    "corsheaders",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "api_gateway.middleware.jwt_auth.JWTAuthMiddleware",
    "api_gateway.middleware.jwt_auth.UserContextMiddleware",
]

ROOT_URLCONF = "api_gateway.urls"


CORS_ALLOW_ALL_ORIGINS = True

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

DATA_UPLOAD_MAX_MEMORY_SIZE = int(os.getenv("DATA_UPLOAD_MAX_MEMORY_SIZE", 104857600))
FILE_UPLOAD_MAX_MEMORY_SIZE = int(os.getenv("FILE_UPLOAD_MAX_MEMORY_SIZE", 104857600))
VIDEO_UPLOAD_MAX_MEMORY_SIZE = int(os.getenv("VIDEO_UPLOAD_MAX_MEMORY_SIZE", 104857600))

WSGI_APPLICATION = "api_gateway.wsgi.application"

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

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_L10N = True
USE_TZ = True
VERIFY_JWT_SIGNATURE = True

STATIC_URL = "/static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

MICROSERVICES = {
    "USER_SERVICE": os.getenv("USER_SERVICE_URL", "http://user-service:8000"),
    "smart_maintenance": os.getenv(
        "SMART_MAINTENANCE_URL", "http://smart_maintenance:8000"
    ),
    "UTILITY_SERVICE": os.getenv("UTILITY_SERVICE_URL", "http://ems:8000"),
    # AI services - Using port 8000 internally (container-to-container communication)
    "AI_CHAT_SERVICE": os.getenv("AI_CHAT_URL", "http://ai-chat:8000"),
    "AI_EXTRACTOR_SERVICE": os.getenv("AI_EXTRACTOR_URL", "http://ai-extractor:8000"),
    "AI_AGENT_SERVICE": os.getenv("AI_AGENT_URL", "http://ai-agent:8000"),
    "ASSEMBLY_SERVICE": os.getenv("ASSEMBLY_SERVICE_URL", "http://assembly:8000"),
    "KAIZEN_SERVICE":os.getenv("KAIZEN_SERVICE_URL","http://kaizen:8000"),
}

# logging configuration
# PROJECT_NAME = 'api_gateway'
# ROOT_LOG_DIR = f'/app_logs/{PROJECT_NAME}'

# os.makedirs(ROOT_LOG_DIR, exist_ok=True)

# LOG_FILENAME = os.path.join(ROOT_LOG_DIR, f"{PROJECT_NAME}.log")

# class ISTFormatter(logging.Formatter):
#     """Custom formatter that converts timestamps to IST"""
#     converter = lambda *args: datetime.now(pytz.timezone('Asia/Kolkata')).timetuple()

#     def formatTime(self, record, datefmt=None):
#         ct = self.converter(record.created)
#         if datefmt:
#             return time.strftime(datefmt, ct)
#         return time.strftime("%Y-%m-%d %H:%M:%S", ct)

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
