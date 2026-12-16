"""WSGI entry point. Vercel preview runs against isolated settings."""
import os
from django.core.wsgi import get_wsgi_application

if os.environ.get("VERCEL_ENV") == "preview" or (
    os.environ.get("VERCEL") and os.environ.get("VERCEL_ENV") != "production"
):
    os.environ["DJANGO_SETTINGS_MODULE"] = "roofing.settings_preview"
else:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "roofing.settings")
application = get_wsgi_application()
app = application
