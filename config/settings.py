import os
import sys
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DEBUG = os.getenv("DEBUG", "False").lower() in {"1", "true", "yes"}
SECRET_KEY = os.getenv("SECRET_KEY", "unsafe-development-key")
if not DEBUG and SECRET_KEY in {"unsafe-development-key", "change-me-in-production", ""}:
    from django.core.exceptions import ImproperlyConfigured
    raise ImproperlyConfigured("Set a unique SECRET_KEY in the production environment.")
ALLOWED_HOSTS = [x.strip() for x in os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if x.strip()]
CSRF_TRUSTED_ORIGINS = [x.strip() for x in os.getenv("CSRF_TRUSTED_ORIGINS", "").split(",") if x.strip()]
KRAFTAA_PUBLIC_BASE_URL = os.getenv("KRAFTAA_PUBLIC_BASE_URL", "https://kraftaa.com").rstrip("/")
KRAFTAA_SUPPORT_VISIBLE = os.getenv("KRAFTAA_SUPPORT_VISIBLE", "false").lower() in {"1", "true", "yes"}
SPOTIFY_SEARCH_ENABLED = os.getenv("SPOTIFY_SEARCH_ENABLED", "false").lower() in {"1", "true", "yes"}
SPOTIFY_CLIENT_ID = os.getenv("SPOTIFY_CLIENT_ID", "").strip()
SPOTIFY_CLIENT_SECRET = os.getenv("SPOTIFY_CLIENT_SECRET", "").strip()
# Replace these provisional profile URLs with Kraftaa's confirmed handles.
KRAFTAA_SOCIAL_LINKS = {
    "instagram": os.getenv("KRAFTAA_INSTAGRAM_URL", "https://www.instagram.com/kraftaa_/").strip(),
    "tiktok": os.getenv("KRAFTAA_TIKTOK_URL", "https://www.tiktok.com/@kraftaa_").strip(),
    "linkedin": os.getenv("KRAFTAA_LINKEDIN_URL", "https://www.linkedin.com/company/kraftaa").strip(),
    "youtube": os.getenv("KRAFTAA_YOUTUBE_URL", "https://www.youtube.com/@kraftaa").strip(),
    "facebook": os.getenv("KRAFTAA_FACEBOOK_URL", "https://www.facebook.com/kraftaa/").strip(),
}

INSTALLED_APPS = [
    "django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes", "django.contrib.humanize",
    "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles",
    "rest_framework", "django_filters",
    "apps.core", "apps.accounts", "apps.orders", "apps.deliverables", "apps.processing", "apps.music", "apps.credits", "apps.referrals", "apps.hub",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "apps.core.middleware.AdminNoIndexMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "templates"], "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request", "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
        "apps.credits.context_processors.credit_nav_balance",
        "apps.core.context_processors.navigation",
    ], "libraries": {"presentation": "apps.core.templatetags.presentation"}},
}]
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

db_url = os.getenv("DATABASE_URL", "")
if db_url:
    parsed = urlparse(db_url)
    query = parse_qs(parsed.query)
    database_options = {key: values[-1] for key, values in query.items() if values}
    if parsed.hostname and parsed.hostname.endswith(".pooler.supabase.com"):
        database_options.setdefault("sslmode", os.getenv("DB_SSLMODE", "require"))
    DATABASES = {"default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": unquote(parsed.path.lstrip("/")),
        "USER": unquote(parsed.username or ""),
        "PASSWORD": unquote(parsed.password or ""),
        "HOST": parsed.hostname,
        "PORT": parsed.port or 5432,
        "CONN_MAX_AGE": int(os.getenv("DATABASE_CONN_MAX_AGE", "60")),
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": database_options,
    }}
else:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}

# A small, shared cache for public board data. Member votes remain live per request.
CACHES = {
    "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"},
    "public_board": {"BACKEND": "django.core.cache.backends.db.DatabaseCache", "LOCATION": "hub_public_board_cache"},
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LANGUAGE_CODE = "en-us"
TIME_ZONE = os.getenv("TIME_ZONE", "Africa/Lagos")
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = ([BASE_DIR / ".asset_build"] if not DEBUG and (BASE_DIR / ".asset_build").is_dir() else []) + [BASE_DIR / "static"]
STATICFILES_BACKEND = (
    "django.contrib.staticfiles.storage.StaticFilesStorage"
    if "test" in sys.argv
    else "whitenoise.storage.CompressedManifestStaticFilesStorage"
)
STORAGES = {"default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
            "staticfiles": {"BACKEND": STATICFILES_BACKEND}}
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "orders:dashboard"
LOGOUT_REDIRECT_URL = "home"
EMAIL_BACKEND = os.getenv("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "hello@example.com")
KRAFTAA_SUPPORT_EMAIL = os.getenv("KRAFTAA_SUPPORT_EMAIL", "").strip() or "support@kraftaa.com"
SECURE_SSL_REDIRECT = os.getenv("SECURE_SSL_REDIRECT", "False").lower() in {"1", "true", "yes"}
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication", "rest_framework.authentication.BasicAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_FILTER_BACKENDS": ["django_filters.rest_framework.DjangoFilterBackend", "rest_framework.filters.SearchFilter", "rest_framework.filters.OrderingFilter"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination", "PAGE_SIZE": 20,
    "DEFAULT_VERSIONING_CLASS": "rest_framework.versioning.NamespaceVersioning",
}
NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY", "")
NVIDIA_LLM_BASE_URL = os.getenv("NVIDIA_LLM_BASE_URL", "https://integrate.api.nvidia.com/v1")
NVIDIA_LLM_MODEL = os.getenv("NVIDIA_LLM_MODEL", "nvidia/nvidia-nemotron-nano-9b-v2")
NVIDIA_ASR_SERVER = os.getenv("NVIDIA_ASR_SERVER", "grpc.nvcf.nvidia.com:443")
NVIDIA_ASR_FUNCTION_ID = os.getenv("NVIDIA_ASR_FUNCTION_ID", "d3fe9151-442b-4204-a70d-5fcc597fd610")
NVIDIA_ASR_LANGUAGE = os.getenv("NVIDIA_ASR_LANGUAGE", "en-US")
NVIDIA_IMAGE_API_URL = os.getenv("NVIDIA_IMAGE_API_URL", "")
NVIDIA_IMAGE_MODEL = os.getenv("NVIDIA_IMAGE_MODEL", "stable-diffusion-3.5-large")
NVIDIA_VIDEO_API_URL = os.getenv("NVIDIA_VIDEO_API_URL", "")
NVIDIA_VIDEO_MODEL = os.getenv("NVIDIA_VIDEO_MODEL", "wan-ai/wan2.2")
PEXELS_API_KEY = os.getenv("PEXELS_API_KEY", "")
FFMPEG_BINARY = os.getenv("FFMPEG_BINARY", "ffmpeg")
FFPROBE_BINARY = os.getenv("FFPROBE_BINARY", "ffprobe")
FFMPEG_ENCODER_THREADS = max(1, min(int(os.getenv("FFMPEG_ENCODER_THREADS", "1")), 4))
PIPELINE_ALLOW_MOCK_AI = os.getenv("PIPELINE_ALLOW_MOCK_AI", "True").lower() in {"1", "true", "yes"}
AI_PROVIDER = os.getenv("AI_PROVIDER", "groq").lower()
GROQ_API_KEY = os.getenv("groq_api_key", os.getenv("GROQ_API_KEY", ""))
GROQ_TRANSCRIPTION_MODEL = os.getenv("GROQ_TRANSCRIPTION_MODEL", "whisper-large-v3-turbo")
GROQ_TEXT_MODEL = os.getenv("GROQ_TEXT_MODEL", "openai/gpt-oss-20b")
GROQ_MAX_COMPLETION_TOKENS = max(1024, min(int(os.getenv("GROQ_MAX_COMPLETION_TOKENS", "8192")), 16384))
GROQ_TRANSCRIPT_WINDOW_CHARS = max(2000, min(int(os.getenv("GROQ_TRANSCRIPT_WINDOW_CHARS", "12000")), 16000))
CLIPPING_CREDIT_RATE_NGN = int(os.getenv("CLIPPING_CREDIT_RATE_NGN", "350"))
CLIPPING_CREDIT_RATE_USD = os.getenv("CLIPPING_CREDIT_RATE_USD", "0.25")
PIPELINE_ANALYSIS_ONLY = os.getenv("PIPELINE_ANALYSIS_ONLY", "False").lower() in {"1", "true", "yes"}
PIPELINE_REQUIRE_APPROVAL = os.getenv("PIPELINE_REQUIRE_APPROVAL", "True").lower() in {"1", "true", "yes"}
PIPELINE_EXECUTION_MODE = os.getenv("PIPELINE_EXECUTION_MODE", "thread").lower()
YOUTUBE_CLIENT_ID = os.getenv("YOUTUBE_CLIENT_ID", "")
YOUTUBE_CLIENT_SECRET = os.getenv("YOUTUBE_CLIENT_SECRET", "")
YOUTUBE_REDIRECT_URI = os.getenv("YOUTUBE_REDIRECT_URI", "")
YOUTUBE_TOKEN_ENCRYPTION_KEY = os.getenv("YOUTUBE_TOKEN_ENCRYPTION_KEY", "")
YOUTUBE_UPLOAD_MAX_BYTES = int(os.getenv("YOUTUBE_UPLOAD_MAX_BYTES", str(2 * 1024 * 1024 * 1024)))
TIKTOK_CLIENT_KEY = os.getenv("TIKTOK_CLIENT_KEY", "")
TIKTOK_CLIENT_SECRET = os.getenv("TIKTOK_CLIENT_SECRET", "")
TIKTOK_REDIRECT_URI = os.getenv("TIKTOK_REDIRECT_URI", "")
TIKTOK_TOKEN_ENCRYPTION_KEY = os.getenv("TIKTOK_TOKEN_ENCRYPTION_KEY", "")
TIKTOK_SCOPES = os.getenv("TIKTOK_SCOPES", "user.info.basic,video.publish,video.upload")
TIKTOK_MEDIA_BASE_URL = os.getenv("TIKTOK_MEDIA_BASE_URL", "").rstrip("/")
CLOUDINARY_CLOUD_NAME = os.getenv("CLOUDINARY_CLOUD_NAME", "")
CLOUDINARY_API_KEY = os.getenv("CLOUDINARY_API_KEY", "")
CLOUDINARY_API_SECRET = os.getenv("CLOUDINARY_API_SECRET", "")
CREATOR_PARTNERSHIP_UPLOAD_MAX_BYTES = max(1, int(os.getenv("CREATOR_PARTNERSHIP_UPLOAD_MAX_BYTES", str(1024 * 1024 * 1024))))
CLOUDINARY_DIRECT_UPLOADS_ENABLED = os.getenv("CLOUDINARY_DIRECT_UPLOADS_ENABLED", "True").lower() in {"1", "true", "yes"}
CLOUDINARY_FALLBACK_ENABLED = os.getenv("CLOUDINARY_FALLBACK_ENABLED", "True").lower() in {"1", "true", "yes"}
MEDIA_PIPELINE_PRIMARY = os.getenv("MEDIA_PIPELINE_PRIMARY", "cloudinary").lower()
_subtitle_font_size = int(os.getenv("SUBTITLE_FONT_SIZE", "52"))
# Legacy values used SRT's default 384x288 ASS canvas. New ASS exports use the
# 1080x1920 portrait canvas, so keep font sizing in output-pixel-like units.
if _subtitle_font_size <= 12:
    _subtitle_font_size *= 6
SUBTITLE_FONT_SIZE = max(36, min(_subtitle_font_size, 72))
_subtitle_margin_v = int(os.getenv("SUBTITLE_MARGIN_V", "440"))
# Older configs used a small margin scale (12-32). Convert those to portrait
# output pixels; new ASS captions use a matching 1080x1920 script canvas.
if _subtitle_margin_v <= 64:
    _subtitle_margin_v *= 18
SUBTITLE_MARGIN_V = max(300, min(_subtitle_margin_v, 650))
SUBTITLE_MAX_WORDS = max(2, min(int(os.getenv("SUBTITLE_MAX_WORDS", "4")), 8))
SUBTITLE_MAX_CHARS = max(16, min(int(os.getenv("SUBTITLE_MAX_CHARS", "30")), 48))
PUBLIC_MEDIA_MAX_BYTES = int(os.getenv("PUBLIC_MEDIA_MAX_BYTES", str(2 * 1024 * 1024 * 1024)))
YOUTUBE_IMPORTS_ENABLED = os.getenv("YOUTUBE_IMPORTS_ENABLED", "True").lower() in {"1", "true", "yes"}
YOUTUBE_SLEEP_MIN = max(10.0, float(os.getenv("YOUTUBE_SLEEP_MIN", "10")))
YOUTUBE_SLEEP_MAX = max(YOUTUBE_SLEEP_MIN, float(os.getenv("YOUTUBE_SLEEP_MAX", "25")))
YOUTUBE_SLEEP_REQUESTS = max(1.5, float(os.getenv("YOUTUBE_SLEEP_REQUESTS", "1.5")))
YOUTUBE_MAX_HEIGHT = max(144, min(1080, int(os.getenv("YOUTUBE_MAX_HEIGHT", "1080"))))
YOUTUBE_BLOCK_COOLDOWN_SECONDS = max(3600, int(os.getenv("YOUTUBE_BLOCK_COOLDOWN_SECONDS", "21600")))
YOUTUBE_PROXY_URL = os.getenv("YOUTUBE_PROXY_URL", "")
YOUTUBE_IP_FAMILY = os.getenv("YOUTUBE_IP_FAMILY", "auto")
YOUTUBE_JS_RUNTIME = os.getenv("YOUTUBE_JS_RUNTIME", "deno")
# Cookie sources are used only by the operator command with --use-auth.
YOUTUBE_COOKIE_FILE = os.getenv("YOUTUBE_COOKIE_FILE", "")
YOUTUBE_COOKIES_BROWSER = os.getenv("YOUTUBE_COOKIES_BROWSER", "")
YOUTUBE_BROWSER_PROFILE = os.getenv("YOUTUBE_BROWSER_PROFILE", "")
CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", "redis://127.0.0.1:6379/0")
CELERY_RESULT_BACKEND = CELERY_BROKER_URL
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = 60 * 60 * 3
CELERY_TASK_ALWAYS_EAGER = os.getenv("CELERY_TASK_ALWAYS_EAGER", "False").lower() in {"1", "true", "yes"}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "render": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "render"},
    },
    "loggers": {
        "apps.processing.services.groq_provider": {
            "handlers": ["console"],
            "level": os.getenv("GROQ_LOG_LEVEL", "INFO").upper(),
            "propagate": False,
        },
    },
}
