"""Public landing preview: no production DB, storage or analytics credentials."""
from secrets import token_urlsafe
from .settings_test import *  # noqa: F403,F401

SECRET_KEY = token_urlsafe(48)
ALLOWED_HOSTS = [".vercel.app", "localhost", "127.0.0.1"]
LEGACY_ROUTES_ENABLED = False
PUBLIC_INDEXING_ENABLED = False
DEBUG = False
