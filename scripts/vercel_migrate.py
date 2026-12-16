"""Leline-style production-only migration hook; no cross-project writes."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROJECT_ID = "prj_KnxJYGpjBtsxfTiCqb56VXJYVQu1"


def main():
    if os.environ.get("VERCEL") != "1":
        raise RuntimeError("Vercel environment unavailable")
    environment = os.environ.get("VERCEL_ENV")
    if environment not in ("production", "preview", "development"):
        raise RuntimeError("VERCEL_ENV missing or invalid")
    if environment != "production":
        print("LIMONA: preview migrations skipped", flush=True)
        return
    if os.environ.get("VERCEL_PROJECT_ID") != PROJECT_ID:
        raise RuntimeError("Unexpected Vercel project; migrations blocked")
    if os.environ.get("VERCEL_GIT_COMMIT_REF") != "main":
        raise RuntimeError("Only main may migrate LIMONA")
    sys.path.insert(0, str(ROOT))
    os.environ["DJANGO_SETTINGS_MODULE"] = "roofing.settings"
    import django
    django.setup()
    from django.conf import settings
    database_url = os.environ.get("DATABASE_URL", "")
    if not database_url:
        if settings.LIMONA_DEV_MODE:
            print("LIMONA: explicit development mode; database not connected, migrations skipped", flush=True)
            return
        raise RuntimeError("LIMONA DATABASE_URL missing")
    from roofing.database_identity import validate_database_url
    import json
    print("LIMONA_DATABASE_IDENTITY " + json.dumps(
        validate_database_url(database_url), sort_keys=True), flush=True)
    from django.db import connection
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_database(), current_user")
        if cursor.fetchone() != ("limona", "postgres"):
            raise RuntimeError("Connected database or role mismatch; migrations blocked")
    from django.core.management import call_command
    call_command("makemigrations", check=True, dry_run=True)
    call_command("migrate", interactive=False)
    print("LIMONA migrations completed", flush=True)


if __name__ == "__main__":
    main()
