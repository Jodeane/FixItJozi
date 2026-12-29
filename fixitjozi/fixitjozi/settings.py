import os
from pathlib import Path
from django.core.exceptions import ImproperlyConfigured
from django.conf.locale import LANG_INFO
from core.languages import LANGUAGE_OPTIONS

BASE_DIR = Path(__file__).resolve().parent.parent
ENVIRONMENT = os.environ.get("DJANGO_ENV", "development")
DEBUG = os.environ.get("DJANGO_DEBUG", "false" if ENVIRONMENT == "production" else "true").lower() == "true"
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "django-insecure-local-fixitjozi-development-only")
if not DEBUG and SECRET_KEY == "django-insecure-local-fixitjozi-development-only":
    raise ImproperlyConfigured("Set DJANGO_SECRET_KEY when DJANGO_DEBUG=false.")
if not DEBUG and len(SECRET_KEY) < 50:
    raise ImproperlyConfigured("Use a random DJANGO_SECRET_KEY with at least 50 characters.")
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,[::1]").split(",")
INSTALLED_APPS = ["django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles", "core",
    "accounts", "residents", "administration", "workers"]
INSTALLED_APPS.append("platformadmin")
MIDDLEWARE = ["django.middleware.security.SecurityMiddleware", "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.csp.ContentSecurityPolicyMiddleware", "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware", "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware", "django.contrib.auth.middleware.AuthenticationMiddleware",
    "accounts.tokens.JWTAuthenticationMiddleware", "accounts.middleware.TeamAccessMiddleware", "django.contrib.messages.middleware.MessageMiddleware", "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "core.monitoring.RequestObservationMiddleware"]
PLATFORM_TELEMETRY_ENABLED = os.environ.get("PLATFORM_TELEMETRY_ENABLED", "1").strip().lower() not in {"0", "false", "no"}
ROOT_URLCONF = "fixitjozi.urls"
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "DIRS": [BASE_DIR / "templates"], "APP_DIRS": True,
    "OPTIONS": {"context_processors": ["django.template.context_processors.request",
    "django.contrib.auth.context_processors.auth", "django.contrib.messages.context_processors.messages",
    "django.template.context_processors.i18n", "core.context_processors.language_options"]}}]
WSGI_APPLICATION = "fixitjozi.wsgi.application"
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": os.environ.get("DJANGO_DB_PATH", str(BASE_DIR / "db.sqlite3")), "OPTIONS": {"timeout": 20}}}
if os.environ.get("POSTGRES_DB"):
    DATABASES["default"] = {"ENGINE": "django.db.backends.postgresql", "NAME": os.environ["POSTGRES_DB"],
        "USER": os.environ.get("POSTGRES_USER", "fixitjozi"), "PASSWORD": os.environ.get("POSTGRES_PASSWORD", ""),
        "HOST": os.environ.get("POSTGRES_HOST", "localhost"), "PORT": os.environ.get("POSTGRES_PORT", "5432"),
        "CONN_MAX_AGE": 60, "CONN_HEALTH_CHECKS": True}
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"}]
LANGUAGE_CODE = "en"
LANGUAGES = [(language["code"], language["name"]) for language in LANGUAGE_OPTIONS]
for language in LANGUAGE_OPTIONS:
    LANG_INFO.setdefault(language["code"], {"code": language["code"], "name": language["english"],
        "name_local": language["name"], "bidi": False})
LOCALE_PATHS = [BASE_DIR / "locale"]
TIME_ZONE = "Africa/Johannesburg"
USE_I18N = True
USE_TZ = True
STATIC_URL = "/static/"
STATIC_ROOT = Path(os.environ.get("DJANGO_STATIC_ROOT", str(BASE_DIR / "staticfiles")))
STORAGES = {"default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage" if DEBUG else "whitenoise.storage.CompressedManifestStaticFilesStorage"}}
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(os.environ.get("DJANGO_MEDIA_ROOT", str(BASE_DIR / "media")))
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "/resident/"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
LANGUAGE_COOKIE_SECURE = not DEBUG
LANGUAGE_COOKIE_SAMESITE = "Lax"
CSRF_FAILURE_VIEW = "core.errors.csrf_failure"
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SECURE_SSL_REDIRECT = os.environ.get("DJANGO_SSL_REDIRECT", "false" if DEBUG else "true").lower() == "true"
SECURE_HSTS_SECONDS = 0 if DEBUG else int(os.environ.get("DJANGO_HSTS_SECONDS", "31536000"))
SECURE_HSTS_INCLUDE_SUBDOMAINS = os.environ.get("DJANGO_HSTS_INCLUDE_SUBDOMAINS", "false").lower() == "true"
SECURE_HSTS_PRELOAD = False
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
CSRF_TRUSTED_ORIGINS = [value for value in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if value]
if os.environ.get("DJANGO_TRUST_PROXY", "false").lower() == "true":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_CSP = {"default-src": ["'self'"], "script-src": ["'self'"],
    "style-src": ["'self'", "'unsafe-inline'"],
    "img-src": ["'self'", "data:", "blob:", "https://tile.openstreetmap.org"],
    "media-src": ["'self'", "blob:"], "connect-src": ["'self'"], "object-src": ["'none'"],
    "base-uri": ["'self'"], "frame-ancestors": ["'none'"], "form-action": ["'self'"]}
OTP_DELIVERY_BACKEND = os.environ.get("OTP_DELIVERY_BACKEND", "console")
OTP_TTL_SECONDS = 120
OTP_RESEND_SECONDS = 60
OTP_MAX_ATTEMPTS = 5
OTP_MAX_SENDS_PER_HOUR = 5
OTP_MAX_SENDS_PER_IP = 25
TWILIO_ACCOUNT_SID = os.environ.get("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN = os.environ.get("TWILIO_AUTH_TOKEN", "")
TWILIO_FROM_NUMBER = os.environ.get("TWILIO_FROM_NUMBER", "")
GEOCODER_ENABLED = os.environ.get("GEOCODER_ENABLED", "true").lower() == "true"
GEOCODER_URL = os.environ.get("GEOCODER_URL", "https://photon.komoot.io/api/")
GEOCODER_USER_AGENT = os.environ.get("GEOCODER_USER_AGENT", "FixItJozi/1.0 (Midrand community reporting)")
GEOCODER_INTERVAL_SECONDS = 1.1
JWT_ACCESS_SECONDS = 600
JWT_REFRESH_SECONDS = 7 * 24 * 60 * 60
TRANSCRIPTION_MODEL_PATH = Path(os.environ.get("TRANSCRIPTION_MODEL_PATH", str(BASE_DIR.parent / ".models/whisper-tiny")))
DATA_UPLOAD_MAX_MEMORY_SIZE = 28 * 1024 * 1024
LOGGING = {"version": 1, "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {"fixitjozi.otp": {"handlers": ["console"], "level": "INFO", "propagate": False}}}
