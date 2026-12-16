"""Isolated settings for CI: never use production database or credentials."""
import os

for key, value in {
    "SECRET_KEY": "test-only-not-for-production",
    "DATABASE_URL": "",
    "LIMONA_DEV_MODE": "true",
    "AWS_STORAGE_BUCKET_NAME": "test-only",
    "AWS_S3_REGION_NAME": "us-east-1",
    "AWS_ACCESS_KEY_ID": "test-only",
    "AWS_SECRET_ACCESS_KEY": "test-only",
    "DB_ENGINE": "django.db.backends.sqlite3",
    "DB_NAME": ":memory:",
    "DB_USER": "",
    "DB_PASSWORD": "",
    "DB_HOST": "",
    "DB_PORT": "",
    "EMAIL_HOST": "localhost",
    "EMAIL_PORT": "25",
    "EMAIL_HOST_USER": "test@example.invalid",
    "EMAIL_HOST_PASSWORD": "",
    "DEFAULT_FROM_EMAIL": "test@example.invalid",
    "STRIPE_SECRET_KEY": "sk_test_placeholder",
    "STRIPE_PUBLISHABLE_KEY": "pk_test_placeholder",
}.items():
    os.environ[key] = value

from .settings import *  # noqa: F403,E402

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
ALLOWED_HOSTS = ["testserver", "localhost"]
PUBLIC_INDEXING_ENABLED = False
