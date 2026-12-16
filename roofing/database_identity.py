"""Non-secret database identity guards for the independent LIMONA database."""
from urllib.parse import urlsplit, unquote

from django.core.exceptions import ImproperlyConfigured

PROJECT_REF = "uzefratcwimhueeytfko"
DATABASE_NAME = "limona"
POOLER_HOST = "aws-0-eu-central-1.pooler.supabase.com"


def validate_database_url(value):
    try:
        parsed = urlsplit(value)
        host = parsed.hostname
        user = unquote(parsed.username or "")
        database = unquote(parsed.path.lstrip("/"))
        pooled = host == POOLER_HOST and user == f"limona_app.{PROJECT_REF}"
        direct = host == f"db.{PROJECT_REF}.supabase.co" and user == "limona_app"
        valid = (parsed.scheme in ("postgres", "postgresql")
                 and database == DATABASE_NAME and parsed.port == 5432
                 and (pooled or direct) and bool(parsed.password))
    except (ValueError, TypeError):
        valid = False
    if not valid:
        raise ImproperlyConfigured("LIMONA database identity mismatch; connection blocked")
    return {"provider": "supabase", "project": PROJECT_REF,
            "database_name": DATABASE_NAME, "role": "limona_app"}
