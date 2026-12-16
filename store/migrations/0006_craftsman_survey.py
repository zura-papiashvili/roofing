import uuid
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("store", "0005_quote_request")]
    operations = [
        migrations.CreateModel(
            name="CraftsmanSurvey",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("label", models.CharField(default="ხელოსანი", max_length=120, verbose_name="ვისთვისაა")),
                ("token", models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                ("active", models.BooleanField(default=True, verbose_name="ბმული აქტიურია")),
                ("answers", models.JSONField(blank=True, default=dict, editable=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("submitted_at", models.DateTimeField(blank=True, editable=False, null=True)),
            ],
            options={"verbose_name":"ხელოსნის კითხვარი","verbose_name_plural":"ხელოსნის კითხვარები","ordering":["-created_at"]},
        )
    ]
