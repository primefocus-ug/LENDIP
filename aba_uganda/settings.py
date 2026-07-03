"""
aba_uganda/settings.py
======================
Settings for the ABA Uganda Loan Management System.

Environment variables are loaded from a .env file using python-decouple.
Never hardcode secrets — always use config() to read from .env.

Local .env file (create this in the project root, never commit to git):
    SECRET_KEY=your-secret-key-here
    DEBUG=True
    DB_NAME=aba_uganda_db
    DB_USER=aba_user
    DB_PASSWORD=yourpassword
    DB_HOST=localhost
    DB_PORT=5432
    REDIS_URL=redis://127.0.0.1:6379/0
    AT_API_KEY=your-africas-talking-key
    AT_USERNAME=sandbox
    TWILIO_ACCOUNT_SID=your-twilio-sid
    TWILIO_AUTH_TOKEN=your-twilio-token
    TWILIO_WHATSAPP_FROM=whatsapp:+14155238886
    EMAIL_HOST_USER=your@email.com
    EMAIL_HOST_PASSWORD=yourpassword
    ALLOWED_HOSTS=yourdomain.com,www.yourdomain.com
"""

from pathlib import Path
from decouple import config, Csv

BASE_DIR = Path(__file__).resolve().parent.parent

# ------------------------------------------------------------------ #
# Security                                                             #
# ------------------------------------------------------------------ #
SECRET_KEY = config("SECRET_KEY", default="change-me-in-production-env-file")
DEBUG      = config("DEBUG", default=False, cast=bool)
ALLOWED_HOSTS = config("ALLOWED_HOSTS", default="127.0.0.1,localhost", cast=Csv())

# ------------------------------------------------------------------ #
# Application definition                                               #
# ------------------------------------------------------------------ #
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third-party
    "django_htmx",
    "django_auditlog",
    "crispy_forms",
    "crispy_bootstrap5",
    "django_celery_beat",
    # Local apps
    "accounts",
    "clients",
    "loans",
    "payments",
    "reminders",
    "reports",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",   # serve static files in production
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django_htmx.middleware.HtmxMiddleware",        # adds request.htmx
    "django_auditlog.middleware.AuditlogMiddleware",        # auto-log authenticated user
]

ROOT_URLCONF = "aba_uganda.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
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

WSGI_APPLICATION = "aba_uganda.wsgi.application"

# ------------------------------------------------------------------ #
# Database — PostgreSQL                                                #
# ------------------------------------------------------------------ #
DATABASES = {
    "default": {
        "ENGINE":   "django.db.backends.postgresql",
        "NAME":     config("DB_NAME",     default="aba_uganda_db"),
        "USER":     config("DB_USER",     default="aba_user"),
        "PASSWORD": config("DB_PASSWORD", default=""),
        "HOST":     config("DB_HOST",     default="localhost"),
        "PORT":     config("DB_PORT",     default="5432"),
        "OPTIONS": {
            "options": "-c search_path=public"
        },
    }
}

# ------------------------------------------------------------------ #
# Auth                                                                 #
# ------------------------------------------------------------------ #
AUTH_USER_MODEL = "accounts.User"
LOGIN_URL       = "/accounts/login/"
LOGIN_REDIRECT_URL  = "/dashboard/"
LOGOUT_REDIRECT_URL = "/accounts/login/"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# ------------------------------------------------------------------ #
# Internationalisation                                                 #
# ------------------------------------------------------------------ #
LANGUAGE_CODE = "en-us"
TIME_ZONE     = "Africa/Kampala"
USE_I18N      = True
USE_TZ        = True

# ------------------------------------------------------------------ #
# Static & media files                                                 #
# ------------------------------------------------------------------ #
STATIC_URL  = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATICFILES_STORAGE = "whitenoise.storage.CompressedManifestStaticFilesStorage"

MEDIA_URL  = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ------------------------------------------------------------------ #
# Crispy Forms                                                         #
# ------------------------------------------------------------------ #
CRISPY_ALLOWED_TEMPLATE_PACKS = "bootstrap5"
CRISPY_TEMPLATE_PACK = "bootstrap5"

# ------------------------------------------------------------------ #
# Celery                                                               #
# ------------------------------------------------------------------ #
REDIS_URL            = config("REDIS_URL", default="redis://127.0.0.1:6379/0")
CELERY_BROKER_URL    = REDIS_URL
CELERY_RESULT_BACKEND = REDIS_URL
CELERY_TIMEZONE      = "Africa/Kampala"
CELERY_BEAT_SCHEDULER = "django_celery_beat.schedulers:DatabaseScheduler"
CELERY_TASK_SERIALIZER   = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_ACCEPT_CONTENT    = ["json"]

# ------------------------------------------------------------------ #
# Africa's Talking (SMS)                                               #
# ------------------------------------------------------------------ #
AT_API_KEY   = config("AT_API_KEY",   default="")
AT_USERNAME  = config("AT_USERNAME",  default="sandbox")
AT_SENDER_ID = config("AT_SENDER_ID", default="ABAUGANDA")

# ------------------------------------------------------------------ #
# Twilio (WhatsApp)                                                    #
# ------------------------------------------------------------------ #
TWILIO_ACCOUNT_SID    = config("TWILIO_ACCOUNT_SID",    default="")
TWILIO_AUTH_TOKEN     = config("TWILIO_AUTH_TOKEN",     default="")
TWILIO_WHATSAPP_FROM  = config("TWILIO_WHATSAPP_FROM",  default="whatsapp:+14155238886")

# ------------------------------------------------------------------ #
# Email (error alerts to CEO)                                          #
# ------------------------------------------------------------------ #
EMAIL_BACKEND      = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST         = config("EMAIL_HOST",         default="smtp.gmail.com")
EMAIL_PORT         = config("EMAIL_PORT",         default=587, cast=int)
EMAIL_USE_TLS      = True
EMAIL_HOST_USER    = config("EMAIL_HOST_USER",    default="")
EMAIL_HOST_PASSWORD= config("EMAIL_HOST_PASSWORD",default="")
DEFAULT_FROM_EMAIL = config("EMAIL_HOST_USER",    default="noreply@abauganda.com")

# ------------------------------------------------------------------ #
# Business rules                                                       #
# ------------------------------------------------------------------ #
# Maximum loan amount a Manager can approve without CEO sign-off
MANAGER_APPROVAL_LIMIT = 5_000_000   # UGX

# ------------------------------------------------------------------ #
# Security headers (enforced in production only)                       #
# ------------------------------------------------------------------ #
if not DEBUG:
    SECURE_SSL_REDIRECT         = True
    SESSION_COOKIE_SECURE       = True
    CSRF_COOKIE_SECURE          = True
    SECURE_HSTS_SECONDS         = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD         = True
    X_FRAME_OPTIONS             = "DENY"
    SECURE_CONTENT_TYPE_NOSNIFF = True
