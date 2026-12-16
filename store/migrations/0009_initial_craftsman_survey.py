import os
import uuid
from django.db import migrations

def seed(apps, schema_editor):
    raw = os.environ.get("LIMONA_INITIAL_SURVEY_TOKEN")
    if not raw or os.environ.get("VERCEL_ENV") != "production":
        return
    Survey = apps.get_model("store", "CraftsmanSurvey")
    Survey.objects.using(schema_editor.connection.alias).get_or_create(
        token=uuid.UUID(raw), defaults={"label": "ხელოსანი", "active": True}
    )

class Migration(migrations.Migration):
    dependencies = [("store", "0008_survey_draft")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
