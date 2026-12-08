import os
from pathlib import Path

from .settings import *  # Inherit the web project's apps, URLs and templates.


USER_DATA_DIR = Path(os.environ["CANTEEN_DESKTOP_DATA_DIR"])
DEBUG = False
SECRET_KEY = (USER_DATA_DIR / "secret.key").read_text(encoding="ascii")
ALLOWED_HOSTS = ["127.0.0.1"]
CSRF_TRUSTED_ORIGINS = []

# The desktop launcher serves this configuration on IPv4 loopback only.
SECURE_SSL_REDIRECT = False
SECURE_HSTS_SECONDS = 0
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": USER_DATA_DIR / "canteen.sqlite3",
        "OPTIONS": {"transaction_mode": "IMMEDIATE"},
    },
}
MEDIA_ROOT = USER_DATA_DIR / "media"
DOCUMENT_STORAGE_IN_DATABASE = False

MIDDLEWARE = [
    MIDDLEWARE[0],
    "whitenoise.middleware.WhiteNoiseMiddleware",
    *MIDDLEWARE[1:],
]
STATIC_ROOT = None
WHITENOISE_USE_FINDERS = True
